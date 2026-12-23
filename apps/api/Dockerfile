FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

# Cài thư viện ngoài /app, vì docker-compose gắn code trên máy host đè lên /app.
# UV_NO_SYNC: khi chạy, uv dùng luôn thư viện đã cài, không cài lại.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_NO_SYNC=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    fonts-noto-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

EXPOSE 8000
