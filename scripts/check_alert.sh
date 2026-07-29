#!/bin/bash
URL="$1"
FAILURES=0

for i in 1 2 3; do
  if curl -sf "$URL/health/ready" > /dev/null; then
    FAILURES=0
  else
    FAILURES=$((FAILURES + 1))
  fi
  sleep 2
done

if [ "$FAILURES" -ge 3 ]; then
  echo "ALERT: API readiness failed 3 consecutive checks"
  exit 1
fi

echo "OK: API readiness healthy"
