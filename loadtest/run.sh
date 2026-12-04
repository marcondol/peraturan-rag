#!/usr/bin/env bash
# Load test headless default: 3 user, ramp 1/detik, 5 menit.
# Ubah lewat env var, mis. USERS=10 RUN_TIME=10m ./run.sh
# Mulai kecil, naik bertahap — setiap /ask ~4.400 prompt token via 9router.
set -euo pipefail
cd "$(dirname "$0")"
HOST="${HOST:-https://rag.marcondol.site}"
USERS="${USERS:-3}"
SPAWN_RATE="${SPAWN_RATE:-1}"
RUN_TIME="${RUN_TIME:-5m}"
locust -f locustfile.py --host "$HOST" \
  --headless -u "$USERS" -r "$SPAWN_RATE" --run-time "$RUN_TIME"
