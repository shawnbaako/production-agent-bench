FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/brain
COPY surface.py /workspace/brain/surface.py

COPY skill-close.md /workspace/brain/skill-close.md
COPY seed_close_db.py /workspace/brain/seed_close_db.py
COPY close_cli.py /workspace/brain/close_cli.py
COPY close_mcp.py /workspace/brain/close_mcp.py
RUN chmod +x /workspace/brain/close_mcp.py

RUN python3 /workspace/brain/seed_close_db.py && rm -f /workspace/brain/seed_close_db.py

CMD ["sleep", "infinity"]
