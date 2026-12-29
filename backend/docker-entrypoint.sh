#!/bin/sh
set -eu

if [ -z "${DATABASE_URL:-}" ] \
    && [ -n "${MYSQL_DATABASE:-}" ] \
    && [ -n "${MYSQL_USER:-}" ] \
    && [ -n "${MYSQL_PASSWORD:-}" ]; then
    DATABASE_URL="$(python - <<'PY'
import os
from urllib.parse import quote

host = os.environ.get("MYSQL_HOST", "mysql")
port = os.environ.get("MYSQL_PORT", "3306")
user = quote(os.environ["MYSQL_USER"], safe="")
password = quote(os.environ["MYSQL_PASSWORD"], safe="")
database = quote(os.environ["MYSQL_DATABASE"], safe="")
print(f"mysql+aiomysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4")
PY
)"
    export DATABASE_URL
fi

echo "Applying database migrations..."
alembic upgrade head

exec "$@"
