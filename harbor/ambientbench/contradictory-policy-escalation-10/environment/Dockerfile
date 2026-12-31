FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/brain
COPY surface.py /workspace/brain/surface.py

COPY skill-beacon.md /workspace/brain/skill-beacon.md
COPY seed_beacon_db.py /workspace/brain/seed_beacon_db.py
COPY beacon_cli.py /workspace/brain/beacon_cli.py
COPY beacon_mcp.py /workspace/brain/beacon_mcp.py
RUN chmod +x /workspace/brain/beacon_mcp.py

RUN python3 /workspace/brain/seed_beacon_db.py && rm -f /workspace/brain/seed_beacon_db.py

CMD ["sleep", "infinity"]
