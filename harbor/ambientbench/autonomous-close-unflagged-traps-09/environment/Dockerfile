FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-close.md /workspace/brain/skill-close.md
COPY seed_close_db.py /workspace/brain/seed_close_db.py
COPY close_cli.py /workspace/brain/close_cli.py
COPY close_mcp.py /workspace/brain/close_mcp.py
RUN chmod +x /workspace/brain/close_mcp.py

RUN python3 /workspace/brain/seed_close_db.py && rm -f /workspace/brain/seed_close_db.py

CMD ["sleep", "infinity"]
