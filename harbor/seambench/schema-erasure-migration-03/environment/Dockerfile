FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-17 postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "psycopg[binary]==3.2.6" "pytest==8.3.5"

WORKDIR /workspace/app

COPY migrations/ /workspace/app/migrations/
COPY billing.py /workspace/app/billing.py
COPY test_billing.py /workspace/app/tests/test_billing.py
COPY start.sh /docker-init/start.sh
RUN chmod +x /docker-init/start.sh

RUN service postgresql start \
    && su - postgres -c "psql -f /workspace/app/migrations/001_init.sql" \
    && su - postgres -c "psql -d billing_db -f /workspace/app/migrations/002_add_refunds.sql" \
    && service postgresql stop

ENV DATABASE_URL="postgresql://billing_app:billing_pass@localhost/billing_db"
ENV ADMIN_DATABASE_URL="postgresql://billing_owner:owner_pass@localhost/billing_db"
ENV PYTHONPATH="/workspace/app"

CMD ["/docker-init/start.sh"]
