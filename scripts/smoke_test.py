#!/usr/bin/env python3
"""Post-deployment smoke test for PulseOps.

Checks that the whole web -> API -> worker flow actually works: submits one
job and waits for it to reach COMPLETED with the correct result.

Usage:
    python scripts/smoke_test.py --base-url http://localhost:8000
"""

import argparse
import sys
import time

import requests


def fail(message: str) -> None:
    print(f"SMOKE TEST FAILED: {message}", file=sys.stderr)
    sys.exit(1)


def check_ready(base_url: str) -> None:
    url = f"{base_url}/health/ready"
    try:
        resp = requests.get(url, timeout=5)
    except requests.RequestException as exc:
        fail(f"could not reach readiness endpoint {url}: {exc}")

    if resp.status_code != 200:
        fail(f"readiness endpoint {url} returned {resp.status_code}: {resp.text}")

    print(f"api is ready ({url} -> 200)")


def submit_job(base_url: str, input_text: str) -> str:
    url = f"{base_url}/jobs"
    try:
        resp = requests.post(url, json={"input": input_text}, timeout=5)
    except requests.RequestException as exc:
        fail(f"could not submit job to {url}: {exc}")

    if resp.status_code != 201:
        fail(f"job submission to {url} returned {resp.status_code}: {resp.text}")

    job_id = resp.json()["job_id"]
    print(f"submitted job_id={job_id} input={input_text!r}")
    return job_id


def wait_for_completion(base_url: str, job_id: str, timeout_seconds: int, poll_interval: float) -> dict:
    url = f"{base_url}/jobs/{job_id}"
    deadline = time.monotonic() + timeout_seconds

    last_status = None
    while time.monotonic() < deadline:
        try:
            resp = requests.get(url, timeout=5)
        except requests.RequestException as exc:
            fail(f"could not poll job status at {url}: {exc}")

        if resp.status_code != 200:
            fail(f"job status check at {url} returned {resp.status_code}: {resp.text}")

        job = resp.json()
        last_status = job["status"]
        print(f"job_id={job_id} status={last_status}")

        if last_status == "COMPLETED":
            return job
        if last_status == "FAILED":
            fail(f"job_id={job_id} moved to FAILED instead of COMPLETED")

        time.sleep(poll_interval)

    fail(
        f"job_id={job_id} did not reach COMPLETED within {timeout_seconds}s "
        f"(last status seen: {last_status})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="API base URL, e.g. http://localhost:8000")
    parser.add_argument("--input", default="hello platform", help="Text to submit as the job input")
    parser.add_argument("--timeout-seconds", type=int, default=60, help="Max time to wait for COMPLETED")
    parser.add_argument("--poll-interval", type=float, default=2.0, help="Seconds between status checks")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")

    check_ready(base_url)
    job_id = submit_job(base_url, args.input)
    job = wait_for_completion(base_url, job_id, args.timeout_seconds, args.poll_interval)

    expected_result = args.input.upper()
    if job.get("result") != expected_result:
        fail(f"job_id={job_id} completed but result was {job.get('result')!r}, expected {expected_result!r}")

    print(f"smoke test passed: job_id={job_id} result={job['result']!r}")


if __name__ == "__main__":
    main()
