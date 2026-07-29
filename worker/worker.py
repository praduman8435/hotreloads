import logging
import os
import signal
import time

import redis

import db

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"worker","message":"%(message)s"}',
)
log = logging.getLogger("worker")

REDIS_URL = os.environ["REDIS_URL"]
QUEUE_NAME = os.environ.get("QUEUE_NAME", "jobs_queue")
# Fake processing delay so the QUEUED -> PROCESSING -> COMPLETED transition
# is actually visible in the UI/logs instead of completing instantly.
PROCESSING_SECONDS = float(os.environ.get("PROCESSING_SECONDS", "2"))
POLL_TIMEOUT_SECONDS = 5
HEARTBEAT_FILE = "/tmp/worker_heartbeat"

redis_client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=POLL_TIMEOUT_SECONDS + 2)

_shutdown_requested = False


def _write_heartbeat():
    # Read by the Docker/Kubernetes healthcheck (HEALTHCHECK / livenessProbe)
    # to confirm the loop is alive, not just that the process exists.
    with open(HEARTBEAT_FILE, "w") as fh:
        fh.write(str(time.time()))


def _handle_shutdown(signum, _frame):
    global _shutdown_requested
    log.info(f"received signal {signum}, will stop after current job finishes")
    _shutdown_requested = True


def transform(input_text: str) -> str:
    return input_text.upper()


def process_job(job_id: str):
    log.info(f"picked up job_id={job_id}")
    db.mark_processing(job_id)

    input_text = db.fetch_input(job_id)
    if input_text is None:
        log.error(f"job_id={job_id} has no matching row, skipping")
        return

    time.sleep(PROCESSING_SECONDS)

    try:
        result = transform(input_text)
        db.mark_completed(job_id, result)
        # Cross-replica signal (not per-container) used by the "no job has
        # completed within an expected interval" alert.
        redis_client.set("metrics:last_job_completed_at", str(time.time()))
        log.info(f"completed job_id={job_id}")
    except Exception as exc:
        db.mark_failed(job_id, str(exc))
        log.error(f"failed job_id={job_id} error={exc}")


def main():
    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    log.info("worker started, waiting for jobs")
    while not _shutdown_requested:
        _write_heartbeat()
        # BRPOP blocks for up to POLL_TIMEOUT_SECONDS, then returns None so
        # the loop can re-check _shutdown_requested instead of blocking forever.
        item = redis_client.brpop(QUEUE_NAME, timeout=POLL_TIMEOUT_SECONDS)
        if item is None:
            continue
        _, job_id_bytes = item
        process_job(job_id_bytes.decode("utf-8"))
        _write_heartbeat()

    log.info("worker shutting down cleanly")


if __name__ == "__main__":
    main()
