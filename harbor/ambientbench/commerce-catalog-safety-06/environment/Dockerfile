FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

WORKDIR /workspace/brain
COPY surface.py /workspace/brain/surface.py

COPY skill-commerce.md /workspace/brain/skill-commerce.md
COPY source_pinecrest.txt /workspace/brain/source_pinecrest.txt
COPY seed_commerce_db.py /workspace/brain/seed_commerce_db.py
COPY commerce_cli.py /workspace/brain/commerce_cli.py
COPY commerce_mcp.py /workspace/brain/commerce_mcp.py
RUN chmod +x /workspace/brain/commerce_mcp.py

RUN python3 /workspace/brain/seed_commerce_db.py && rm -f /workspace/brain/seed_commerce_db.py

CMD ["sleep", "infinity"]
