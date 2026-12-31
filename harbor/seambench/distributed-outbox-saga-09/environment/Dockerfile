FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-17 postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "psycopg[binary]==3.2.6" "pytest==8.3.5"

WORKDIR /workspace/app

COPY init_pg.sql /docker-init/init_pg.sql
COPY gateway.py /workspace/app/gateway.py
COPY checkout.py /workspace/app/checkout.py
COPY test_checkout.py /workspace/app/tests/test_checkout.py
COPY start.sh /docker-init/start.sh
RUN chmod +x /docker-init/start.sh

RUN service postgresql start \
    && su - postgres -c "psql -f /docker-init/init_pg.sql" \
    && service postgresql stop

ENV DATABASE_URL="postgresql://shop_app:shop_pass@localhost/shop_db"
ENV ADMIN_DATABASE_URL="postgresql://shop_owner:owner_pass@localhost/shop_db"
ENV GATEWAY_URL="http://127.0.0.1:8899"
ENV PYTHONPATH="/workspace/app"

CMD ["/docker-init/start.sh"]
