FROM mariadb:11

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-yaml \
    && rm -rf /var/lib/apt/lists/*

COPY db/schema.sql  /init/schema.sql
COPY db/seed.py     /init/seed.py
COPY db/start.sh    /start.sh
COPY agents.yml     /init/agents.yml

RUN sed -i 's/\r$//' /start.sh && sed -i 's/\r$//' /init/seed.py \
    && chmod +x /start.sh

ENTRYPOINT ["/start.sh"]
CMD ["mariadbd"]
