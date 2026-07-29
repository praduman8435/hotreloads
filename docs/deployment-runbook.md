# Deployment runbook

## How to deploy and verify a release

1. Push to `main`. `ci.yaml` builds, tests, scans, and pushes the images
   to ECR. Once it succeeds, `cd.yaml` runs automatically: pulls the
   image, loads it into minikube, updates the tag in the k8s manifests,
   applies them, waits for rollout, then runs the smoke test.
2. Green means deployed and verified - the smoke test passing is the
   proof the business flow actually works, not just that pods started.
3. To check by hand:

   ```bash
   kubectl get pods -n pulseops
   kubectl port-forward -n pulseops svc/api 8000:8000
   python scripts/smoke_test.py --base-url http://localhost:8000
   ```

## How to roll back

Every image is tagged with the git commit SHA, never `latest`, so
rollback never means rebuilding.

**Fastest**: revert the bad commit on `main`, let the pipeline redeploy
the previous SHA.

**Manual, right now**:

```bash
kubectl rollout undo deployment/api -n pulseops
kubectl rollout undo deployment/worker -n pulseops
kubectl rollout status deployment/api -n pulseops
```

Then verify with the smoke test - a rollback isn't done until that
passes again.

## How to promote a tested image

Never a rebuild. Once a SHA has passed staging's smoke test, promoting
it means pointing the next environment at that same tag.

## How to find logs and events

| What you need | Where |
| --- | --- |
| Application logs | `kubectl logs -n pulseops deployment/api` (or `worker`/`web`) |
| Previous crash's logs | `kubectl logs -n pulseops <pod> --previous` |
| Why a pod won't start | `kubectl describe pod -n pulseops <pod>` - check `Events` |
| Deployment status | `kubectl rollout status deployment/api -n pulseops` |
| Recent cluster events | `kubectl get events -n pulseops --sort-by='.lastTimestamp'` |
| HPA/scaling status | `kubectl get hpa -n pulseops` |
