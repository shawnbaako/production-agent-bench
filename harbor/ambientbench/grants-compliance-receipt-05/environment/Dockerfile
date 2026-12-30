FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-grants.md /workspace/brain/skill-grants.md
COPY seed_grants_db.py /workspace/brain/seed_grants_db.py
COPY grants_cli.py /workspace/brain/grants_cli.py
COPY grants_mcp.py /workspace/brain/grants_mcp.py
RUN chmod +x /workspace/brain/grants_mcp.py

RUN python3 /workspace/brain/seed_grants_db.py && rm -f /workspace/brain/seed_grants_db.py

CMD ["sleep", "infinity"]
