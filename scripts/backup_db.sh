#!/bin/bash
BACKUP_DIR="/opt/meridian/backups"
DB_HOST="${DB_HOST:-localhost}"
DB_NAME="meridian"
DB_USER="meridian_app"
DB_PASS="M3ridian_db!"
S3_BUCKET="${BACKUP_S3_BUCKET:-ch-meridian-backups}"
RETENTION_DAYS=14

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/meridian_${TIMESTAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

PGPASSWORD="$DB_PASS" pg_dump -h "$DB_HOST" -U "$DB_USER" "$DB_NAME" | gzip > "$BACKUP_FILE"

if [ $? -eq 0 ]; then
    echo "$(date) Backup created: $BACKUP_FILE"
    if command -v aws &> /dev/null; then
        aws s3 cp "$BACKUP_FILE" "s3://$S3_BUCKET/db/" --quiet
        echo "$(date) Uploaded to s3://$S3_BUCKET/db/"
    fi
else
    echo "$(date) ERROR: Backup failed" >&2
    exit 1
fi

find "$BACKUP_DIR" -name "*.sql.gz" -mtime +${RETENTION_DAYS} -delete
