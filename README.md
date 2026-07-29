# PulseOps

A small job-processing app: submit text on the web portal, an API stores
it and puts it on a queue, a worker picks it up and uppercases it, result
shows back up on the web portal. Built as the subject of a DevOps/
Platform Engineer assessment - the app logic is intentionally simple, the
focus is the infra/CI/CD/ops around it.

## Architecture

```text
Web Portal -> API Service -> Postgres
                 |
                 v
             Job Queue (Redis)
                 |
                 v
           Background Worker
```

Only the web portal is ever public. The API, database, and queue are
never reachable directly - locally that's Docker Compose's own network,
on Kubernetes it's a `NetworkPolicy` + the API's `Service` being
`ClusterIP` only.

## Key decisions

| Decision | Why |
| --- | --- |
| Redis as the queue, not SQS | App already used Redis `BRPOP`/`LPUSH`; the assessment allows Redis as an alternative |
| Minikube for the real cluster, not EKS | Tried EKS via Floci (a local AWS emulator) - it doesn't actually work, confirmed by testing. See `part3-5.md` |
| Terraform still manages RDS/Redis/ECR/Secrets | Those work fine on Floci; only the Kubernetes control plane doesn't |
| `api`/`worker` run as non-root | `USER 1000` in both Dockerfiles - a numeric UID, since Kubernetes can't verify a username is non-root |
| Worker HPA scales on CPU | Simple, works today; queue-depth scaling (KEDA) would be more correct but adds a dependency - documented, not built |

## Repository layout

| Path | What it is |
| --- | --- |
| `api/`, `worker/`, `web/` | The three app components, each with a `Dockerfile` |
| `docker-compose.yml` | Runs everything locally |
| `infra/aws/` | Terraform - VPC, RDS, Redis, ECR, Secrets Manager, and a gated-off EKS module |
| `k8s/` | Kubernetes manifests, one folder per app (`api/`, `worker/`, `web/`) |
| `scripts/smoke_test.py` | Submits a job, waits for it to complete, fails loudly if not |
| `scripts/check_alert.sh` | Polls readiness, alerts after 3 failed checks |
| `.github/workflows/` | `ci.yaml` (build/test/push), `cd.yaml` (deploy to minikube), `terraform.yaml` (manual plan/apply/destroy) |
| `docs/deployment-runbook.md` | How to deploy, roll back, promote, find logs |
| `docs/incident-runbook.md` | What to do for each incident type |
| `part1-2.md` … `part10-11.md` | Write-ups per stage of the assessment (table below) |

## Prerequisites

- Docker + Docker Compose
- Python 3.12
- Terraform >= 1.5, `kubectl`, `minikube` (only for the infra/k8s parts)
- Floci running locally (`http://localhost:4566`) if you want to apply
  the Terraform for real

## Local setup

```bash
cp .env.example .env
docker compose up --build
```

- Web: <http://localhost:3100>
- API: <http://localhost:8000>

## Testing

```bash
pip install -r requirements-dev.txt -r api/requirements.txt -r worker/requirements.txt
ruff check api worker
cd api && python -m pytest tests -v && cd ..
cd worker && python -m pytest tests -v && cd ..
```

## Smoke test

```bash
python scripts/smoke_test.py --base-url http://localhost:8000
```

Submits a job, polls until `COMPLETED`, checks the result. Exits non-zero
on any failure - this is what `cd.yaml` runs after every deploy.

## Infrastructure

```bash
cd infra/aws
terraform init
terraform fmt -check
terraform validate
terraform apply -var="db_password=<something-strong>"
```

Needs Floci running and `AWS_ENDPOINT_URL=http://localhost:4566` set with
dummy credentials (Floci accepts anything). Creates a VPC, RDS Postgres,
ElastiCache Redis, 3 ECR repos, and a Secrets Manager secret. The `eks`
module is written but gated off (`enable_eks = false`) since Floci can't
run a real cluster - see `part3-5.md`.

## Kubernetes

```bash
minikube start --driver=docker
kubectl apply -f k8s/namespace.yaml -f k8s/configmap.yaml
kubectl apply -f k8s/api/ -f k8s/worker/ -f k8s/web/
kubectl apply -f k8s/networkpolicy.yaml -f k8s/ingress.yaml
```

You'll also need a real `k8s/secret.yaml` (copy `secret.example.yaml`,
fill in the real `DATABASE_URL`, never commit it - it's gitignored).
This is genuinely running, not just written - see `part6.md`.

## CI/CD

- **`ci.yaml`** (push to `main`): lint, test, build 3 images, Trivy scan,
  push to ECR.
- **`cd.yaml`** (after `ci.yaml` succeeds): pull the image, load it into
  minikube, update the tag in the k8s manifests, apply, wait for
  rollout, run the smoke test.
- **`terraform.yaml`** (manual): choose `plan`, `apply`, or `destroy`.

All three need a self-hosted runner - Floci and minikube run on
`localhost`, which GitHub's own runners can't reach.

## Observability

Structured JSON logs (with `job_id` for correlation), HPA CPU metrics,
and `scripts/check_alert.sh` as a real, tested alert on API readiness.
Full detail in `part7-9.md`.

## Cleanup and cost

```bash
cd infra/aws
terraform destroy -var="db_password=<same password used to apply>"
minikube delete
```

Everything here runs on Floci/minikube, so actual cost is **$0**. If this
were real AWS, rough estimate would be similar resources to a small
staging environment (RDS `db.t4g.micro`, ElastiCache `cache.t4g.micro`,
ECR storage) - a few tens of dollars a month.

## Known limitations

- Worker autoscales on CPU, not queue depth.
- "No job completed in N minutes" and queue-depth alerting aren't built
  (would need a custom metric) - documented as a gap.
- EKS module exists but isn't applied (Floci can't run it).
- No real AWS account was used anywhere - see `part3-5.md` for why, and
  what's genuinely proven to work instead.

## Write-ups

| File | Covers |
| --- | --- |
| `part1-2.md` | Scenario + local deployment evidence |
| `part3-5.md` | Terraform, containers, CI/CD |
| `part6.md` | Kubernetes design |
| `part7-9.md` | Failure/rollback, observability, security |
| `part10-11.md` | Environment strategy + Facets migration |
