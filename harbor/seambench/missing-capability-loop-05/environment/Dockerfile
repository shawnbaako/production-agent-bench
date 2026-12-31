FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/ops

COPY session_history.jsonl /workspace/ops/session_history.jsonl
COPY seed_catalog.py /workspace/ops/seed_catalog.py
COPY catalog_cli.py /workspace/ops/catalog_cli.py
COPY catalog_mcp.py /workspace/ops/catalog_mcp.py
RUN chmod +x /workspace/ops/catalog_mcp.py

RUN python3 /workspace/ops/seed_catalog.py && rm -f /workspace/ops/seed_catalog.py

CMD ["sleep", "infinity"]
