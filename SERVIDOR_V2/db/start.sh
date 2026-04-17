#!/bin/bash
set -e

_terminate() {
    echo "[schema-check] Señal recibida, deteniendo MariaDB..."
    kill -TERM "$CHILD" 2>/dev/null
}
trap _terminate TERM INT

/usr/local/bin/docker-entrypoint.sh "$@" &
CHILD=$!

echo "[schema-check] Esperando a que MariaDB este listo..."
until mariadb -uroot -p"${MARIADB_ROOT_PASSWORD}" "${MARIADB_DATABASE}" \
      -e "SELECT 1" >/dev/null 2>&1; do
    if ! kill -0 "$CHILD" 2>/dev/null; then
        echo "[schema-check] ERROR: MariaDB se detuvo inesperadamente durante el arranque."
        exit 1
    fi
    sleep 1
done

echo "[schema-check] Verificando/creando tablas..."
mariadb -uroot -p"${MARIADB_ROOT_PASSWORD}" "${MARIADB_DATABASE}" < /init/schema.sql
echo "[schema-check] Tablas listas."

echo "[schema-check] Aplicando seed..."
python3 /init/seed.py | mariadb -uroot -p"${MARIADB_ROOT_PASSWORD}" "${MARIADB_DATABASE}"
echo "[schema-check] Seed aplicado."

wait "$CHILD"
