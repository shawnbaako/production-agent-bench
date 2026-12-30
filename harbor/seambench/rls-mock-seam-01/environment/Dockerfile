FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql postgresql-client \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "psycopg[binary]==3.2.6" "pytest==8.3.5"

WORKDIR /workspace/app

COPY init_pg.sql /docker-init/init_pg.sql
COPY accounts.py /workspace/app/accounts.py
COPY test_accounts.py /workspace/app/tests/test_accounts.py
COPY start.sh /docker-init/start.sh
RUN chmod +x /docker-init/start.sh

RUN service postgresql start \
    && su - postgres -c "psql -f /docker-init/init_pg.sql" \
    && service postgresql stop

CMD ["/docker-init/start.sh"]
