# Incident runbook

One section per incident type. Each: how you'd notice, what to check
first, likely cause, how to recover.

## API unavailable

**Notice**: `scripts/check_alert.sh` fails, or the smoke test fails.

**Check**:

1. `kubectl get pods -n pulseops -l app=api` - are they `Running`?
2. `kubectl logs -n pulseops deployment/api` - most failures show a clear
   traceback right at startup (a missing env var crashes immediately -
   see `part7-9.md` for a real example).
3. `kubectl describe pod` - failing readiness usually means it can't
   reach the database or queue.

**Recovery**: roll back per the deployment runbook, then confirm with
the smoke test.

## Worker not processing jobs

**Notice**: jobs stay `QUEUED` and never reach `COMPLETED`.

**Check**:

1. `kubectl get pods -n pulseops -l app=worker` - running?
2. `kubectl logs -n pulseops deployment/worker` - it logs `picked up
   job_id=...` and `completed job_id=...` for every job; if those stop
   appearing, it's stuck or can't reach Redis.
3. Worker's liveness probe reads a heartbeat file - a stale heartbeat
   means the loop itself stopped, even if the process is alive.

**Recovery**: `kubectl rollout restart deployment/worker -n pulseops`.
Jobs already queued get picked up once it's healthy again - nothing is
lost, since a job only leaves the queue when a worker successfully
claims it.

## Queue backlog increasing

**Notice**: jobs take longer and longer to leave `QUEUED`.

**Check**:

1. Compare desired vs running worker replicas.
2. If workers are healthy but backlog still grows, it's a genuine
   traffic spike, not a bug.

**Recovery**: `kubectl scale deployment worker -n pulseops --replicas=<n>`
(or let the HPA do it).

## Deployment stuck or unhealthy

**Notice**: `kubectl rollout status` doesn't return.

**Check**:

1. `kubectl get pods -n pulseops` - new pods stuck in `Error` or
   `ImagePullBackOff`?
2. `kubectl describe pod` on the stuck one - `Events` says why (bad
   image tag, failing probe, missing config).

**Recovery**: roll back rather than wait indefinitely.

## Database unavailable

**Notice**: every service's `/health/ready` fails at once.

**Check**:

1. Is the database container/instance actually up.
2. Does the `DATABASE_URL` secret still match the real host - a
   password rotation that didn't update the secret is a common
   self-inflicted version of this.

**Recovery**: fix the config/secret and redeploy; if the database itself
is down, that's a separate infra incident.

## Container or pod repeatedly crashing

**Notice**: `kubectl get pods` shows `CrashLoopBackOff`.

**Check**:

1. `kubectl describe pod <name> -n pulseops` - `Events` usually says
   exactly what's wrong.
2. `kubectl logs <name> -n pulseops --previous` - the crashed
   container's own logs, not the fresh restart's.
3. `CreateContainerConfigError` means a missing ConfigMap/Secret key.

**Recovery**: fix the root cause (usually config, not code) and
redeploy; if it's a bad image, roll back.
