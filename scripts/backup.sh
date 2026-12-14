#!/usr/bin/env bash
# PostgreSQL yedegi: backups/ altina sikistirilmis dump yazar, 14 gunden
# eski yedekleri siler. Cron ile gunluk calistir:
#   0 3 * * * /path/to/jobhunter-ai/scripts/backup.sh >> /var/log/jobhunter-backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p backups

STAMP="$(date +%Y%m%d-%H%M%S)"
FILE="backups/db-$STAMP.sql.gz"

docker compose exec -T db pg_dump \
  -U "${POSTGRES_USER:-jobhunter}" \
  "${POSTGRES_DB:-jobhunter}" | gzip > "$FILE"

find backups -name 'db-*.sql.gz' -mtime +14 -delete

echo "Backup written: $FILE"
