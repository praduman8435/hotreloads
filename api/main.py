import logging
import os
import uuid

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import db
from schemas import JobCreateRequest, JobCreateResponse, JobDetail, JobSummary

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"api","message":"%(message)s"}',
)
log = logging.getLogger("api")

REDIS_URL = os.environ["REDIS_URL"]
QUEUE_NAME = os.environ.get("QUEUE_NAME", "jobs_queue")

redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=2)

app = FastAPI(title="PulseOps API")

# Local dev only: web portal and API are separate containers/ports.
# In the production Kubernetes/ingress setup, the frontend is served
# same-origin behind a reverse proxy, so this is not needed there.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    db.init_schema()
    log.info("api startup complete, schema ready")


@app.get("/health/live")
def health_live():
    return {"status": "alive"}


@app.get("/health/ready")
def health_ready():
    try:
        db.check_connection()
    except Exception as exc:
        log.error(f"readiness check failed: db unavailable: {exc}")
        raise HTTPException(status_code=503, detail="database unavailable")

    try:
        redis_client.ping()
    except Exception as exc:
        log.error(f"readiness check failed: queue unavailable: {exc}")
        raise HTTPException(status_code=503, detail="queue unavailable")

    return {"status": "ready"}


@app.post("/jobs", response_model=JobCreateResponse, status_code=201)
def create_job(req: JobCreateRequest):
    job_id = str(uuid.uuid4())
    db.create_job(job_id, req.input)
    redis_client.lpush(QUEUE_NAME, job_id)
    log.info(f"job created job_id={job_id}")
    return JobCreateResponse(job_id=job_id)


@app.get("/jobs", response_model=list[JobSummary])
def get_jobs():
    rows = db.list_jobs()
    return [
        JobSummary(
            id=str(r["id"]),
            status=r["status"],
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


@app.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: str):
    row = db.get_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="job not found")
    return JobDetail(
        id=str(row["id"]),
        input_text=row["input_text"],
        status=row["status"],
        result=row["result"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
