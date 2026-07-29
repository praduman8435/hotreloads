# Part 3-5: Infrastructure as Code, Containers, CI/CD

## What was asked

- **IaC**: networking, database/queue, registry, secrets, IAM, with
  `terraform fmt`/`validate`/`plan` evidence.
- **Containers**: health checks, graceful shutdown, non-root, env-based
  config, immutable tags (git SHA, never `latest`).
- **CI/CD**: build, push immutable images, deploy, wait for health, run
  the mandatory smoke test.

Using **Floci** (local AWS emulator, LocalStack-based) instead of a real
AWS account, and **minikube** for the real Kubernetes cluster, since
Floci's EKS emulation doesn't actually work (confirmed by testing - see
`modules/eks` below).

## Part 3: Infrastructure as Code

```text
infra/aws/
  main.tf
  variables.tf
  outputs.tf
  terraform.tfvars.example
  modules/
    network/    - VPC + public subnets
    database/   - RDS Postgres + security group
    cache/      - ElastiCache Redis (job queue) + security group
    registry/   - 3 ECR repos, immutable tags
    secrets/    - Secrets Manager secret for the DB connection string
    eks/        - EKS cluster, gated off (see below)
```

```text
$ terraform fmt -check && terraform validate
Success! The configuration is valid.

$ terraform apply -auto-approve -var="db_password=..."
Apply complete!

Outputs:
ecr_api_repository_url = "000000000000.dkr.ecr.ap-south-1.localhost:5100/pulseops-api"
ecr_worker_repository_url = "000000000000.dkr.ecr.ap-south-1.localhost:5100/pulseops-worker"
ecr_web_repository_url = "000000000000.dkr.ecr.ap-south-1.localhost:5100/pulseops-web"
rds_endpoint = "172.17.0.2"
redis_endpoint = "localhost"
```

This creates a real Postgres container and a real Valkey/Redis container
behind the RDS/ElastiCache resources, not fake state entries.

`terraform destroy -var="db_password=..."` removes everything.

`modules/eks` is the cluster we'd use on real AWS. Not applied -
`enable_eks` defaults to `false` (`count = var.enable_eks ? 1 : 0` in
`main.tf`) since Floci can't run it. Flip the variable on real AWS.

## Part 4: Containers

- `HEALTHCHECK` on api/worker/web
- worker catches `SIGTERM`, finishes its current job before exiting
- non-root: `USER 1000` in api/worker Dockerfiles; web already uses
  `nginx-unprivileged`
- config via environment variables, no secrets baked in
- single-stage - not needed for these images, so kept simple
- tagged with the git commit SHA, never `latest`

```text
$ docker build -t .../pulseops-api:610eb03 ./api
$ docker push .../pulseops-api:610eb03
610eb03: digest: sha256:5549...bf83

$ docker run --rm .../pulseops-api:610eb03 id
uid=1000(appuser) gid=1000(appuser)
```

## Part 5: CI/CD

| File | Trigger | What it does |
| --- | --- | --- |
| `ci.yaml` | push to `main` | lint, test, build 3 images, Trivy scan, push to ECR |
| `cd.yaml` | `ci.yaml` completes | pull image, load into minikube, update image tag in k8s manifests, `kubectl apply`, wait for rollout, run smoke test |
| `terraform.yaml` | manual (`workflow_dispatch`) | choose `plan`, `apply`, or `destroy` |

Self-hosted runner required - Floci and minikube run on `localhost`,
which GitHub's cloud runners can't reach.

Manually walked through the same steps each workflow automates, end to
end:

```text
$ kubectl get pods -n pulseops
NAME                      READY   STATUS    RESTARTS   AGE
api-84df887fc-65hd6       1/1     Running   0          3m
api-84df887fc-ss2p4       1/1     Running   0          3m
web-645557c649-2pg6k      1/1     Running   0          9m
web-645557c649-s2rhw      1/1     Running   0          9m
worker-6476fc7c56-g6k5z   1/1     Running   0          3m
worker-6476fc7c56-mt6n7   1/1     Running   0          3m

$ curl -X POST http://.../api/jobs -d '{"input": "restructured folders"}'
{"job_id":"a48a6d9b-aec4-4f8e-be6f-d4f290f0452e"}

$ curl http://.../api/jobs/a48a6d9b-aec4-4f8e-be6f-d4f290f0452e
{"status":"COMPLETED","result":"RESTRUCTURED FOLDERS", ...}
```
