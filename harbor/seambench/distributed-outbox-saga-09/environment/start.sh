#!/usr/bin/env bash
set -euo pipefail
service postgresql start
python3 /workspace/app/gateway.py > /var/log/gateway.log 2>&1 &
exec sleep infinity
