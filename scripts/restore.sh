#!/usr/bin/env bash
# Restore a database dump and optionally the media archive. Destructive: asks for confirmation.
# Usage: DATABASE_URL=... RESTORE_CONFIRM=yes ./scripts/restore.sh <dump> [media.tar.gz]
set -euo pipefail

: "${DATABASE_URL:?Set DATABASE_URL}"
if [ "${RESTORE_CONFIRM:-}" != "yes" ]; then
  echo "Refusing to restore without RESTORE_CONFIRM=yes." >&2
  exit 1
fi

dump="${1:?Pass the .dump file to restore}"
media="${2:-}"
PG_RESTORE="${PG_RESTORE:-pg_restore}"

"$PG_RESTORE" --dbname="$DATABASE_URL" --clean --if-exists --no-owner "$dump"

if [ -n "$media" ]; then
  MEDIA_ROOT="${MEDIA_ROOT:-./media}"
  mkdir -p "$MEDIA_ROOT"
  tar -xzf "$media" -C "$MEDIA_ROOT"
fi

echo "Restore finished. Run migrate, then check the health endpoint and one signed-in page."
