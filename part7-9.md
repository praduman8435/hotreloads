# Part 7-9: Controlled Failure, Observability, Security

## What was asked

- **Part 7**: introduce one harmless failure, show it in logs/events,
  explain diagnosis, roll back, verify, write an incident note.
- **Part 8**: minimum health signals, at least one alert/check, on-call
  judgement.
- **Part 9**: secrets, CI/CD identity, least privilege, networking,
  non-root, vulnerability handling, secret rotation.

## Part 7: Controlled failure and rollback

Chosen failure: required environment variable missing (removed the
ConfigMap reference from `api`'s deployment, so `REDIS_URL` disappears).

```text
$ kubectl apply -f broken-deployment.yaml
$ kubectl get pods -n pulseops -l app=api
api-5b4bdf56d5-g99js   1/1   Running
api-5b4bdf56d5-jkbtm   1/1   Running
api-8f78c8c4b-wjg6b    0/1   Error

$ kubectl logs api-8f78c8c4b-wjg6b
  File "/app/main.py", line 18, in <module>
    REDIS_URL = os.environ["REDIS_URL"]
KeyError: 'REDIS_URL'
```

Diagnosis: `kubectl get pods` shows the new ReplicaSet's pod in `Error`
while the old ones stay `Running` (rolling update never proceeds past
`maxUnavailable: 0`) - `kubectl logs` on the new pod shows the exact
`KeyError` immediately.

Rollback and verification:

```text
$ kubectl rollout undo deployment/api -n pulseops
deployment.apps/api rolled back
$ kubectl apply -f k8s/api/deployment.yaml
deployment "api" successfully rolled out

$ curl -X POST http://.../api/jobs -d '{"input": "post rollback check"}'
{"job_id":"238ea39a-f202-4d75-aa0e-ca902fa9e465"}
$ curl http://.../api/jobs/238ea39a-...
{"status":"COMPLETED","result":"POST ROLLBACK CHECK", ...}
```

Guardrail: the app fails fast (crashes immediately instead of limping
along), and the rolling update strategy (`maxUnavailable: 0`) means the
old healthy pods never got taken down - zero downtime during the whole
incident.

### Incident note

| Field | Content |
| --- | --- |
| What failed | `api` pod crash-looping - `KeyError: 'REDIS_URL'` |
| User impact | None - old pods kept serving, rollout never completed |
| Detection | New pod stuck in `Error`, rollout never finishes |
| Root cause | ConfigMap reference removed from the deployment |
| Recovery | `kubectl rollout undo` + reapply the correct manifest |
| Prevention | Fail-fast app startup + `maxUnavailable: 0` rollout strategy |

## Part 8: Observability

| Signal | Where |
| --- | --- |
| API availability/errors | readiness/liveness probes, `kubectl get pods` |
| Worker health | heartbeat-file liveness probe |
| Structured logs | JSON with `job_id` for correlation |
| Resource/scaling signal | HPA CPU metrics |
| Restarts/deployment status | `kubectl get events`, `kubectl rollout status` |

Real structured log line:

```text
{"time":"2026-07-29 22:35:12,162","level":"INFO","service":"api","message":"job created job_id=5a2a30a9-d0ce-4514-9f03-f23fed2e87b2"}
```

**Alert implemented**: `scripts/check_alert.sh` - polls `/health/ready`
three times, alerts (exit 1) if all three fail. Tested for real, not just
written:

```text
$ ./scripts/check_alert.sh http://localhost:8098
OK: API readiness healthy

$ kubectl scale deployment api -n pulseops --replicas=0
$ ./scripts/check_alert.sh http://localhost:8100
ALERT: API readiness failed 3 consecutive checks
(exit code 1)

$ kubectl scale deployment api -n pulseops --replicas=2
$ ./scripts/check_alert.sh http://localhost:8101
OK: API readiness healthy
```

**Not implemented**: "no job completed in N minutes" and queue-depth
alerting need a custom metric (e.g. the worker's
`metrics:last_job_completed_at` Redis key exported somewhere) - noted as
a gap rather than built, to avoid adding a new dependency.

**On-call judgement**:

| Page at 3AM | Wait until business hours |
| --- | --- |
| API readiness alert firing (real outage) | Gradual resource growth |
| Database unreachable | Vulnerability scan findings |
| Worker not processing any jobs | Slow but working requests |

Rule: does a real user's request fail right now? If yes, page. If it's a
trend, it's a ticket.

## Part 9: Security and secrets

| Area | How it's handled |
| --- | --- |
| App/DB secrets | Kubernetes Secret at runtime; Secrets Manager on real AWS (`infra/aws/modules/secrets`) |
| CI/CD identity | Floci uses dummy credentials (`test`/`test` - not real AWS keys); real AWS would use OIDC federation, no long-lived keys |
| Least privilege | Every ServiceAccount has `automountServiceAccountToken: false`; the (design-only) EKS module's IAM roles are scoped to just what they need |
| Public vs private | Only `web` is reachable (Ingress + NetworkPolicy); `api` only reachable from `web` |
| Container permissions | All three images run as non-root (`USER 1000`), `allowPrivilegeEscalation: false`, capabilities dropped |
| Vulnerability handling | Trivy scan in `ci.yaml`, ECR `scan_on_push` |
| Secret rotation | See below |

```text
$ kubectl get sa -n pulseops -o jsonpath='{range .items[*]}{.metadata.name}={.automountServiceAccountToken}{"\n"}{end}'
api=false
web=false
worker=false
```

**Scenario: rotate the database password without downtime.**

1. Update the value in Secrets Manager (or the Kubernetes Secret).
2. Force a rolling restart (`kubectl rollout restart deployment/api
   deployment/worker`).
3. Because the rollout replaces pods one at a time (old pod stays up
   until the new one is ready), the API never stops serving - old pods
   keep using the old password until they're individually replaced.
4. Once all pods are on the new secret, the old password is fully
   retired.
