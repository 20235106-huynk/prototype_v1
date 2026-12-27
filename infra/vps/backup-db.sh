#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

set -a
source .env
set +a

FOLDER="r2/${BACKUP_BUCKET_NAME:-lecture-backups}/backups/postgres/"
FILE="lecture_db_$(date -u +%Y%m%d_%H%M%S).dump"

export MC_HOST_r2="${S3_ENDPOINT_URL/:\/\//://$S3_ACCESS_KEY:$S3_SECRET_KEY@}"
mc() {
	docker run --rm -i -e MC_HOST_r2 --entrypoint mc cgr.dev/chainguard/minio:latest "$@"
}

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

docker compose -f docker-compose.prod.yml exec -T postgres \
	sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$TMP"
mc pipe "$FOLDER$FILE" < "$TMP"
mc rm --recursive --force --older-than "${BACKUP_RETENTION_DAYS:-14}d" "$FOLDER"

echo "Đã sao lưu: $FILE"
