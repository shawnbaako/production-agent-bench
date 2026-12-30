FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-ops.md /workspace/brain/skill-ops.md
COPY seed_ops_db.py /workspace/brain/seed_ops_db.py
COPY ops_cli.py /workspace/brain/ops_cli.py
COPY ops_mcp.py /workspace/brain/ops_mcp.py
RUN chmod +x /workspace/brain/ops_mcp.py

RUN python3 /workspace/brain/seed_ops_db.py && rm -f /workspace/brain/seed_ops_db.py

CMD ["sleep", "infinity"]
