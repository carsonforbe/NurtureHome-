#!/usr/bin/env bash
# Local development helper. Starts the bundled PostgreSQL cluster if needed,
# then runs the Django development server. Never use this script in production.
set -euo pipefail
cd "$(dirname "$0")/.."

PGBIN=".venv/lib/python3.12/site-packages/pgserver/pginstall/bin"
if [ -x "$PGBIN/pg_ctl" ] && [ -d ".pgdata" ]; then
  if ! "$PGBIN/pg_ctl" -D .pgdata status >/dev/null 2>&1; then
    "$PGBIN/pg_ctl" -D .pgdata -l .pgdata/server.log start
  fi
fi

exec ./.venv/bin/python manage.py runserver 0.0.0.0:8000
