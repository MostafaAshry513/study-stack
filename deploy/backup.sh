#!/usr/bin/env bash
# Nightly backup: PostgreSQL dump + uploaded materials + config.
set -euo pipefail
BACKUP_DIR="${BACKUP_DIR:-$HOME/openmaic-stack/backups}"
REPO="${OPENMAIC_REPO:-$HOME/OpenMAIC-main}"
STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "$BACKUP_DIR"

pg_dump -h 127.0.0.1 -U postgres -d openmaic -Fc -f "$BACKUP_DIR/openmaic-$STAMP.dump"
tar -czf "$BACKUP_DIR/materials-$STAMP.tar.gz" -C "$REPO" data/materials 2>/dev/null || true
tar -czf "$BACKUP_DIR/config-$STAMP.tar.gz" -C "$REPO" .env.local openmaic.yml 2>/dev/null || true
find "$BACKUP_DIR" -type f -mtime +14 -delete
echo "backup done: $STAMP ($(du -sh "$BACKUP_DIR" | cut -f1) total)"
