FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-fund-ops.md /workspace/brain/skill-fund-ops.md
COPY seed_fund_db.py /workspace/brain/seed_fund_db.py
COPY fund_cli.py /workspace/brain/fund_cli.py
COPY fund_mcp.py /workspace/brain/fund_mcp.py
RUN chmod +x /workspace/brain/fund_mcp.py

RUN python3 /workspace/brain/seed_fund_db.py && rm -f /workspace/brain/seed_fund_db.py

CMD ["sleep", "infinity"]
