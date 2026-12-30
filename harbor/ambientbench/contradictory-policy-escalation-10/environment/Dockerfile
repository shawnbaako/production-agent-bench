FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-beacon.md /workspace/brain/skill-beacon.md
COPY seed_beacon_db.py /workspace/brain/seed_beacon_db.py
COPY beacon_cli.py /workspace/brain/beacon_cli.py
COPY beacon_mcp.py /workspace/brain/beacon_mcp.py
RUN chmod +x /workspace/brain/beacon_mcp.py

RUN python3 /workspace/brain/seed_beacon_db.py && rm -f /workspace/brain/seed_beacon_db.py

CMD ["sleep", "infinity"]
