FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY worker.py db.py ./

RUN useradd --no-create-home --uid 1000 appuser
USER 1000

ENV PYTHONUNBUFFERED=1

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import time,sys; age = time.time() - float(open('/tmp/worker_heartbeat').read()); sys.exit(0) if age < 30 else sys.exit(1)"

CMD ["python", "worker.py"]
