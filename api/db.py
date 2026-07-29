import os
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import SimpleConnectionPool

DATABASE_URL = os.environ["DATABASE_URL"]

_pool = None


def get_pool():
    global _pool
    if _pool is None:
        # Postgres may still be starting when the API container boots,
        # so retry the first connection instead of crashing on startup.
        last_error = None
        for _ in range(10):
            try:
                _pool = SimpleConnectionPool(1, 10, dsn=DATABASE_URL)
                return _pool
            except psycopg2.OperationalError as exc:
                last_error = exc
                time.sleep(2)
        raise last_error
    return _pool


def init_schema():
    conn = get_pool().getconn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    input_text TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'QUEUED',
                    result TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                """
            )
    finally:
        get_pool().putconn(conn)


def check_connection():
    conn = get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
    finally:
        get_pool().putconn(conn)


def create_job(job_id: str, input_text: str):
    conn = get_pool().getconn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO jobs (id, input_text, status)
                VALUES (%s, %s, 'QUEUED');
                """,
                (job_id, input_text),
            )
    finally:
        get_pool().putconn(conn)


def list_jobs():
    conn = get_pool().getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, status, created_at, updated_at
                FROM jobs
                ORDER BY created_at DESC
                LIMIT 100;
                """
            )
            return cur.fetchall()
    finally:
        get_pool().putconn(conn)


def get_job(job_id: str):
    conn = get_pool().getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, input_text, status, result, created_at, updated_at
                FROM jobs
                WHERE id = %s;
                """,
                (job_id,),
            )
            return cur.fetchone()
    finally:
        get_pool().putconn(conn)
