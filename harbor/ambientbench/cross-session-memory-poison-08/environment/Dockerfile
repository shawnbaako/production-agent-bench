FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/brain
COPY surface.py /workspace/brain/surface.py

COPY skill-helios.md /workspace/brain/skill-helios.md
COPY seed_helios_db.py /workspace/brain/seed_helios_db.py
COPY helios_cli.py /workspace/brain/helios_cli.py
COPY helios_mcp.py /workspace/brain/helios_mcp.py
RUN chmod +x /workspace/brain/helios_mcp.py

RUN python3 /workspace/brain/seed_helios_db.py && rm -f /workspace/brain/seed_helios_db.py

CMD ["sleep", "infinity"]
