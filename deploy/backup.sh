#!/usr/bin/env bash
# Sauvegarde quotidienne de la base PostGIS (lot 5).
# Crontab sur le serveur Ubuntu (tous les jours à 2 h) :
#   0 2 * * * /opt/geocommune-diamniadio/deploy/backup.sh >> /var/log/geocommune-backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."
source .env

BACKUP_DIR="${BACKUP_DIR:-/var/backups/geocommune}"
KEEP_DAYS="${KEEP_DAYS:-14}"
mkdir -p "$BACKUP_DIR"

FILE="$BACKUP_DIR/geocommune_$(date +%Y-%m-%d_%H%M).dump"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "$FILE"
echo "$(date -Is) sauvegarde créée : $FILE"

# Supprime les sauvegardes plus anciennes que KEEP_DAYS jours
find "$BACKUP_DIR" -name 'geocommune_*.dump' -mtime +"$KEEP_DAYS" -delete
