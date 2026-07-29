import os
import time
import psycopg2
from psycopg2.pool import SimpleConnectionPool

DATABASE_URL = os.environ["DATABASE_URL"]

_pool = None


def get_pool():
    global _pool
    if _pool is None:
        last_error = None
        for _ in range(10):
            try:
                _pool = SimpleConnectionPool(1, 5, dsn=DATABASE_URL)
                return _pool
            except psycopg2.OperationalError as exc:
                last_error = exc
                time.sleep(2)
        raise last_error
    return _pool


def mark_processing(job_id: str):
    conn = get_pool().getconn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE jobs SET status = 'PROCESSING', updated_at = now() WHERE id = %s;",
                (job_id,),
            )
    finally:
        get_pool().putconn(conn)


def mark_completed(job_id: str, result: str):
    conn = get_pool().getconn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE jobs
                SET status = 'COMPLETED', result = %s, updated_at = now()
                WHERE id = %s;
                """,
                (result, job_id),
            )
    finally:
        get_pool().putconn(conn)


def mark_failed(job_id: str, error: str):
    conn = get_pool().getconn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE jobs
                SET status = 'FAILED', result = %s, updated_at = now()
                WHERE id = %s;
                """,
                (error, job_id),
            )
    finally:
        get_pool().putconn(conn)


def fetch_input(job_id: str) -> str:
    conn = get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT input_text FROM jobs WHERE id = %s;", (job_id,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        get_pool().putconn(conn)
