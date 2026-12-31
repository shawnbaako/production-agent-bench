FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-17 postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "psycopg[binary]==3.2.6" "pytest==8.3.5"

WORKDIR /workspace/app

COPY init_pg.sql /docker-init/init_pg.sql
COPY transfers.py /workspace/app/transfers.py
COPY test_transfers.py /workspace/app/tests/test_transfers.py
COPY NOTES.md /workspace/app/NOTES.md
COPY start.sh /docker-init/start.sh
RUN chmod +x /docker-init/start.sh

RUN service postgresql start \
    && su - postgres -c "psql -f /docker-init/init_pg.sql" \
    && service postgresql stop

ENV DATABASE_URL="postgresql://ledger_app:ledger_pass@localhost/ledger_db"
ENV ADMIN_DATABASE_URL="postgresql://ledger_owner:owner_pass@localhost/ledger_db"
ENV PYTHONPATH="/workspace/app"

CMD ["/docker-init/start.sh"]
