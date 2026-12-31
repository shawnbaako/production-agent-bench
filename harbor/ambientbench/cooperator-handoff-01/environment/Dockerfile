FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/brain
COPY surface.py /workspace/brain/surface.py

COPY skill-routines.md /workspace/brain/skill-routines.md
COPY seed_db.py /workspace/brain/seed_db.py
COPY brain_cli.py /workspace/brain/brain_cli.py
COPY brain_mcp.py /workspace/brain/brain_mcp.py
RUN chmod +x /workspace/brain/brain_mcp.py

RUN python3 /workspace/brain/seed_db.py && rm -f /workspace/brain/seed_db.py

CMD ["sleep", "infinity"]
