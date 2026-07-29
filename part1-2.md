# Part 1-2: Scenario and Working Deployment Evidence

## Scenario

PulseOps: a user submits text from the web portal, the API stores it and
puts it on a queue, a worker picks it up and processes it, and the result
shows up back in the web portal.

Flow: `QUEUED -> PROCESSING -> COMPLETED`
Example: input `hello platform` -> result `HELLO PLATFORM`

## Architecture

```text
Internet
   |
   v
Web Portal (public)
   |
   v
API Service (private) -----> Database (private)
   |
   v
Job Queue (private)
   |
   v
Background Worker (private)
```

Only the web portal is public. The API, database, queue, and worker are
never exposed directly.

## How to run it locally

```bash
cp .env.example .env
docker compose up --build
```

- Web: <http://localhost:3100>
- API: <http://localhost:8000>
- Readiness endpoint: <http://localhost:8000/health/ready>

## Evidence: all services running

```text
$ docker compose ps
NAME                       STATUS                    PORTS
hotreloads-asgn-api-1      Up (healthy)              0.0.0.0:8000->8000/tcp
hotreloads-asgn-db-1       Up (healthy)              0.0.0.0:5432->5432/tcp
hotreloads-asgn-redis-1    Up (healthy)              0.0.0.0:6379->6379/tcp
hotreloads-asgn-web-1      Up (healthy)              0.0.0.0:3100->8080/tcp
hotreloads-asgn-worker-1   Up (healthy)
```

```text
$ curl http://localhost:8000/health/ready
{"status":"ready"}

$ curl http://localhost:8000/health/live
{"status":"alive"}
```

## Evidence: a job completed successfully

Submitted a job through the API:

```text
$ curl -X POST http://localhost:8000/jobs -H "Content-Type: application/json" -d '{"input": "hello platform"}'
{"job_id":"d8a807e5-8c2f-40ec-ac94-e68e214b7a36"}
```

Polled it until it finished:

```text
$ curl http://localhost:8000/jobs/d8a807e5-8c2f-40ec-ac94-e68e214b7a36
{"status":"PROCESSING", "result":null, ...}

$ curl http://localhost:8000/jobs/d8a807e5-8c2f-40ec-ac94-e68e214b7a36
{"status":"COMPLETED", "result":"HELLO PLATFORM", ...}
```

## Evidence: worker actually processed it

```text
$ docker compose logs worker
{"level":"INFO","service":"worker","message":"picked up job_id=d8a807e5-8c2f-40ec-ac94-e68e214b7a36"}
{"level":"INFO","service":"worker","message":"completed job_id=d8a807e5-8c2f-40ec-ac94-e68e214b7a36"}
```
