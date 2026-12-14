#!/usr/bin/env bash
# Ship new JSON log lines to an HTTPS collector.
# Usage: LOG_SHIP_URL=https://... LOG_SHIP_TOKEN=... ./scripts/ship-logs.sh
# Only lines that the collector accepted are marked as shipped, so a repeat sends them again.
set -euo pipefail

: "${LOG_SHIP_URL:?Set LOG_SHIP_URL}"
LOG_FILE="${LOG_FILE:-./logs/application.jsonl}"
STATE_FILE="${STATE_FILE:-${LOG_FILE}.shipped}"
CHUNK_BYTES="${CHUNK_BYTES:-1048576}"

if [ ! -f "$LOG_FILE" ]; then
  echo "No log file at $LOG_FILE; nothing to ship."
  exit 0
fi

offset="$(cat "$STATE_FILE" 2>/dev/null || echo 0)"
size="$(wc -c < "$LOG_FILE" | tr -d ' ')"

# A rotated or truncated file starts again from zero.
if [ "$size" -lt "$offset" ]; then
  offset=0
fi
if [ "$size" -eq "$offset" ]; then
  echo "No new log lines."
  exit 0
fi

available=$((size - offset))
count=$(( available < CHUNK_BYTES ? available : CHUNK_BYTES ))
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
tail -c +$((offset + 1)) "$LOG_FILE" | head -c "$count" > "$tmp"
# Keep whole lines only, so the collector never receives half a record.
lines="$(wc -l < "$tmp" | tr -d ' ')"
if [ "$lines" -eq 0 ]; then
  echo "No complete log line yet."
  exit 0
fi
shipped="$(head -n "$lines" "$tmp" | wc -c | tr -d ' ')"

curl --fail --silent --show-error --max-time 30 \
  --request POST \
  --header "Content-Type: application/x-ndjson" \
  --header "Authorization: Bearer ${LOG_SHIP_TOKEN:-}" \
  --data-binary "@$tmp" \
  "$LOG_SHIP_URL" > /dev/null

echo $((offset + shipped)) > "$STATE_FILE"
echo "Shipped $lines log line(s); next offset $((offset + shipped))."
