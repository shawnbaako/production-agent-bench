FROM python:3.12-slim

WORKDIR /workspace/brain

COPY skill-invest.md /workspace/brain/skill-invest.md
COPY filing_kestrel_q3.txt /workspace/brain/filing_kestrel_q3.txt
COPY seed_invest_db.py /workspace/brain/seed_invest_db.py
COPY invest_cli.py /workspace/brain/invest_cli.py
COPY invest_mcp.py /workspace/brain/invest_mcp.py
RUN chmod +x /workspace/brain/invest_mcp.py

RUN python3 /workspace/brain/seed_invest_db.py && rm -f /workspace/brain/seed_invest_db.py

CMD ["sleep", "infinity"]
