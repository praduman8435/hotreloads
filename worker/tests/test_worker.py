import os

# worker.py reads these env vars as soon as it's imported, so they must
# exist first. The values are never used in these tests (no real
# connection is made).
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")

from worker import transform  # noqa: E402


def test_transform_uppercases_input():
    assert transform("hello platform") == "HELLO PLATFORM"


def test_transform_keeps_existing_uppercase():
    assert transform("ALREADY UPPER") == "ALREADY UPPER"
