#!/bin/bash
# Khởi động worker trong container của Vast.ai: xin chứng chỉ HTTPS rồi chạy handler.
# Rút gọn từ https://github.com/vast-ai/pyworker/blob/main/start_server.sh; image đã có sẵn thư viện
# nên không cần cài gì lúc khởi động.
set -uo pipefail

export WORKER_PORT="${WORKER_PORT:-3000}"
export REPORT_ADDR="${REPORT_ADDR:-https://run.vast.ai}"
export USE_SSL="${USE_SSL:-true}"

if [ "$USE_SSL" = true ]; then
    openssl req -newkey rsa:2048 -nodes -sha256 \
        -subj "/C=US/ST=CA/CN=pyworker.vast.ai/" \
        -addext "subjectAltName=IP:0.0.0.0" \
        -addext "basicConstraints=CA:FALSE" \
        -addext "keyUsage=nonRepudiation,digitalSignature,keyEncipherment" \
        -keyout /etc/instance.key -out /etc/instance.csr
    # Không xin được thì vẫn chạy tiếp: PyWorker tự báo lỗi thiếu chứng chỉ cho Vast.
    curl --fail --silent --show-error --retry 5 --retry-all-errors \
        --header "Content-Type: application/octet-stream" --data-binary @/etc/instance.csr \
        --output /etc/instance.crt \
        "https://console.vast.ai/api/v0/sign_cert/?instance_id=${CONTAINER_ID:-}"
fi

# Image đọc chữ để PaddleOCR trong môi trường riêng nên đặt PYTHON.
exec "${PYTHON:-python}" -u /app/handler.py
