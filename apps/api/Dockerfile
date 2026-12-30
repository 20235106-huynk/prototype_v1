FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

# Build từ gốc repo, vì API cần cả gói môn: docker build -f apps/api/Dockerfile .
# Cài thư viện ngoài /workspace, vì docker-compose gắn code trên máy host đè lên đó.
# UV_NO_SYNC: khi chạy, uv dùng luôn thư viện đã cài, không cài lại.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_NO_SYNC=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    fonts-noto-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Tectonic vẽ hình khoa học: bản cố định, kiểm mã trước khi cài (spec/04 mục 6).
ARG TECTONIC_VERSION=0.17.0
ARG TARGETARCH=amd64
RUN case "$TARGETARCH" in \
      amd64) arch=x86_64; sum=8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7 ;; \
      arm64) arch=aarch64; sum=b10954a95404f3ab2328d2fa59a5ebab8e657f893fab096f98be8db7c0c979b8 ;; \
      *) echo "Chưa hỗ trợ kiến trúc $TARGETARCH" && exit 1 ;; \
    esac \
    && curl -fsSL -o /tmp/tectonic.tar.gz "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40${TECTONIC_VERSION}/tectonic-${TECTONIC_VERSION}-${arch}-unknown-linux-musl.tar.gz" \
    && echo "$sum  /tmp/tectonic.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/tectonic.tar.gz -C /usr/local/bin tectonic \
    && rm /tmp/tectonic.tar.gz
ENV TECTONIC_CACHE_DIR=/opt/tectonic-cache

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Giữ đúng cây thư mục của repo để đường dẫn ../../packages/subject-packs vẫn đúng.
WORKDIR /workspace/apps/api

COPY apps/api/pyproject.toml apps/api/uv.lock ./
# Gói môn cài sau, để sửa gói môn không phải cài lại mọi thư viện.
RUN uv sync --frozen --no-dev --no-install-project --no-install-package lecture-subject-packs

# Vẽ mọi hình mẫu để nạp bộ nhớ đệm gói LaTeX, vì lúc chạy không tải gì nữa. Chỉ chép phần
# cần thiết (và để trống app/media/__init__.py) để sửa code khác không phải nạp lại.
COPY apps/api/app/__init__.py /tmp/warm/app/
COPY apps/api/app/core/__init__.py apps/api/app/core/config.py /tmp/warm/app/core/
COPY apps/api/app/media/figures /tmp/warm/app/media/figures
RUN cd /tmp/warm \
    && touch app/media/__init__.py \
    && /opt/venv/bin/python -m app.media.figures.samples \
    && rm -rf /tmp/warm

COPY packages/subject-packs /workspace/packages/subject-packs
RUN uv sync --frozen --no-dev --no-install-project

COPY apps/api ./

EXPOSE 8000
