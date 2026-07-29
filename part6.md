# Part 6: Kubernetes Design

## What was asked

API Deployment (probes, resource limits, non-root, rollout strategy),
Worker Deployment (independent scaling, graceful termination, safe
in-flight job handling), Service/Ingress (public routing only for
web/frontend), ConfigMap/Secret separation, HPA/PDB, ServiceAccount/
NetworkPolicy - plus explanations of scaling, termination safety,
CrashLoopBackOff investigation, environment differences, and image
promotion. A live cluster is optional - we have one running for real
(minikube, see part3-5.md for why not EKS).

## Manifests (`k8s/`)

```text
k8s/
  namespace.yaml
  configmap.yaml
  secret.example.yaml
  networkpolicy.yaml
  ingress.yaml
  api/
    serviceaccount.yaml
    deployment.yaml
    service.yaml
    hpa.yaml
    pdb.yaml
  worker/
    serviceaccount.yaml
    deployment.yaml
    hpa.yaml
    pdb.yaml
  web/
    serviceaccount.yaml
    deployment.yaml
    service.yaml
```

One folder per app, one file per resource type. Shared resources
(namespace, config, secret, network policy, ingress) stay at the root.

## Real evidence (running on minikube right now)

```text
$ kubectl get pods -n pulseops
NAME                      READY   STATUS    RESTARTS   AGE
api-84df887fc-65hd6       1/1     Running   0          3m
api-84df887fc-ss2p4       1/1     Running   0          3m
web-645557c649-2pg6k      1/1     Running   0          9m
web-645557c649-s2rhw      1/1     Running   0          9m
worker-6476fc7c56-g6k5z   1/1     Running   0          3m
worker-6476fc7c56-mt6n7   1/1     Running   0          3m

$ kubectl exec -n pulseops deployment/api -- id
uid=1000(appuser) gid=1000(appuser)

$ kubectl get hpa -n pulseops
NAME     REFERENCE           TARGETS       MINPODS   MAXPODS   REPLICAS
api      Deployment/api      cpu: 4%/70%   2         5         2
worker   Deployment/worker   cpu: 2%/70%   2         5         2

$ kubectl get pdb -n pulseops
NAME     MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS
api      N/A             1                 1
worker   N/A             1                 1

$ kubectl get networkpolicy -n pulseops
NAME                   POD-SELECTOR   AGE
allow-ingress-to-web   app=web        25m
allow-web-to-api       app=api        25m
default-deny-ingress   <none>         25m
```

Probes (`kubectl describe deployment api`):

```text
Limits:      cpu: 250m   memory: 256Mi
Requests:    cpu: 100m   memory: 128Mi
Liveness:    http-get http://:8000/health/live  delay=10s timeout=3s period=10s #failure=3
Readiness:   http-get http://:8000/health/ready delay=5s  timeout=3s period=5s  #failure=3
```

`timeoutSeconds`/`failureThreshold` are set explicitly on every probe.

```text
$ kubectl get deployment worker -o jsonpath='{.spec.template.spec.terminationGracePeriodSeconds}'
60
$ kubectl get serviceaccount api -o jsonpath='{.automountServiceAccountToken}'
false
```

Ingress tested through minikube's real `ingress-nginx` controller, not a
`kubectl port-forward` shortcut to the Service:

```text
$ curl -H "Host: pulseops.example.com" -X POST http://<ingress>/api/jobs -d '{"input": "through real ingress"}'
{"job_id":"7f9fa4f9-ebe0-479a-8935-e2f913372a2b"}

$ curl -H "Host: pulseops.example.com" http://<ingress>/api/jobs/7f9fa4f9-...
{"status":"COMPLETED","result":"THROUGH REAL INGRESS", ...}
```

## Explanations

**How api and worker scale independently.** Separate Deployments,
separate HPAs - scaling one never touches the other's replica count.

**How worker termination avoids losing jobs.** `worker/worker.py` catches
`SIGTERM` and finishes its current job before exiting.
`terminationGracePeriodSeconds: 60` gives it time to do that before
Kubernetes sends `SIGKILL`.

**How I'd investigate a `CrashLoopBackOff`.**

1. `kubectl describe pod <name>` - `Events` usually says exactly what's
   wrong.
2. `kubectl logs <name> --previous` - the crashed container's own logs,
   not the fresh restart's.
3. `CreateContainerConfigError` means a missing ConfigMap/Secret key.
4. A failing `livenessProbe` might mean the app is genuinely unhealthy, or
   `initialDelaySeconds` is too tight.

**How environment differences are represented.** One namespace, no
environment suffix. Multiple environments would use a
`kustomization.yaml` overlay per environment, patching replica counts,
resource limits, and the image tag - not copying the base manifests.

**How image promotion works.** Build once, tag with the git SHA, push
once. Promoting means pointing the next environment's overlay at that
same SHA - never a rebuild.

## Image references

`api/deployment.yaml`, `worker/deployment.yaml`, `web/deployment.yaml`
point at the real ECR repository URL with tag `:latest` -
`kubectl apply -f k8s/` is meaningful on its own. `cd.yaml` only swaps
the tag after pushing a new image.

`imagePullPolicy: IfNotPresent` is required - without it, `:latest`
defaults to `Always`, and minikube's node can't reach the `*.localhost`
registry to re-pull (confirmed: pods went `ImagePullBackOff` without it).
