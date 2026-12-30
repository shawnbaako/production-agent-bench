#!/usr/bin/env bash
set -euo pipefail
python3 /workspace/app/server.py >/tmp/billing_server.log 2>&1 &
exec sleep infinity
