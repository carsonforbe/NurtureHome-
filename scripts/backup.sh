#!/usr/bin/env bash
# Back up the database and the encrypted media directory, with checksums.
# Usage: DATABASE_URL=... MEDIA_ROOT=... BACKUP_DIR=... ./scripts/backup.sh
set -euo pipefail

: "${DATABASE_URL:?Set DATABASE_URL}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
MEDIA_ROOT="${MEDIA_ROOT:-./media}"
PG_DUMP="${PG_DUMP:-pg_dump}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_DIR"
dump="$BACKUP_DIR/nurture-db-$stamp.dump"
"$PG_DUMP" "$DATABASE_URL" --format=custom --no-owner --file="$dump"

files=("$dump")
if [ -d "$MEDIA_ROOT" ]; then
  media="$BACKUP_DIR/nurture-media-$stamp.tar.gz"
  tar -czf "$media" -C "$MEDIA_ROOT" .
  files+=("$media")
fi

sha256sum "${files[@]}" > "$BACKUP_DIR/nurture-$stamp.sha256"
echo "Backup complete: $BACKUP_DIR/nurture-$stamp.sha256"
echo "Copy this set to encrypted off-site storage and record the restore drill."
