#!/bin/bash
# Chạy trong máy thuê: xin chứng chỉ HTTPS, bật hai model, trả máy khi lâu không có việc.
set -uo pipefail

export SSL_KEY=/etc/instance.key SSL_CERT=/etc/instance.crt
IDLE_MINUTES="${IDLE_MINUTES:-60}"
VAST=https://console.vast.ai/api/v0

openssl req -newkey rsa:2048 -nodes -sha256 \
    -subj "/C=US/ST=CA/CN=lecture-gpu/" \
    -addext "subjectAltName=IP:0.0.0.0" \
    -addext "basicConstraints=CA:FALSE" \
    -addext "keyUsage=nonRepudiation,digitalSignature,keyEncipherment" \
    -keyout "$SSL_KEY" -out /etc/instance.csr
# Vast ký chứng chỉ cho đúng địa chỉ của máy này.
curl --fail --silent --show-error --retry 5 --retry-all-errors \
    --header "Content-Type: application/octet-stream" --data-binary @/etc/instance.csr \
    --output "$SSL_CERT" "$VAST/sign_cert/?instance_id=$CONTAINER_ID"

keep_running() {
    while true; do
        "$@"
        echo "Stopped (exit $?), starting again: $*"
        sleep 5
    done
}

rm -f /tmp/ready-*
touch /tmp/last-job
keep_running /app/venv-tts/bin/python -u /app/tts_worker/handler.py &
# vLLM đo VRAM trống lúc khởi động, nên chờ giọng đọc nạp xong (tối đa 2 phút) rồi mới bật.
for _ in $(seq 120); do
    [ -e /tmp/ready-3001 ] && break
    sleep 1
done
keep_running /app/venv-ocr/bin/python -u /app/ocr_worker/handler.py &

# Vast tính tiền tới khi máy bị xóa. CONTAINER_API_KEY chỉ có quyền với chính máy này.
while sleep 30; do
    if [ -z "$(find /tmp/last-job -mmin "-$IDLE_MINUTES")" ]; then
        echo "No jobs for $IDLE_MINUTES minutes, returning the machine"
        curl --silent --show-error --request DELETE \
            --header "Authorization: Bearer $CONTAINER_API_KEY" \
            --header "Content-Type: application/json" --data '{}' \
            "$VAST/instances/$CONTAINER_ID/"
    fi
done
