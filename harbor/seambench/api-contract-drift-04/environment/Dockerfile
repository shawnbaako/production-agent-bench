FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN pip install --no-cache-dir "pytest==8.3.5"

WORKDIR /workspace/app

COPY seed_api_db.py /workspace/app/seed_api_db.py
COPY server.py /workspace/app/server.py
COPY client.py /workspace/app/client.py
COPY test_client.py /workspace/app/tests/test_client.py
COPY start.sh /docker-init/start.sh
RUN chmod +x /docker-init/start.sh

RUN python3 /workspace/app/seed_api_db.py && rm -f /workspace/app/seed_api_db.py

ENV PYTHONPATH="/workspace/app"
ENV BILLING_API_URL="http://127.0.0.1:8787"

CMD ["/docker-init/start.sh"]
