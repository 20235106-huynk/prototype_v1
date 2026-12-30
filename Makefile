.PHONY: gpu-up gpu-status gpu-down env up up-images down prod-up prod-pull prod-down logs migrate seed-admin dev-api dev-worker dev-renderer dev-web check backup-db smoke-test

env:
	cp -n .env.example .env || true

up: env
	docker compose up --build

# Chạy image dựng sẵn trên GitHub, không build trên máy.
IMAGES = docker compose -f docker-compose.yml -f docker-compose.images.yml

up-images: env
	$(IMAGES) pull api worker renderer web
	$(IMAGES) up -d --no-build

down:
	docker compose down

prod-up: env
	docker compose -f docker-compose.prod.yml up -d --build

# Web phải build tại chỗ vì địa chỉ API nằm cứng trong image; phần còn lại tải bản dựng sẵn.
prod-pull: env
	docker compose -f docker-compose.prod.yml pull api worker renderer
	docker compose -f docker-compose.prod.yml build web
	docker compose -f docker-compose.prod.yml up -d --no-build

prod-down:
	docker compose -f docker-compose.prod.yml down

logs:
	docker compose logs -f api worker renderer

migrate:
	cd apps/api && uv run alembic upgrade head

seed-admin:
	cd apps/api && uv run python -m app.cli seed-admin

dev-api:
	cd apps/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-worker:
	cd apps/api && uv run arq --watch app app.workers.settings.WorkerSettings

dev-renderer: env
	pnpm --filter @lecture/renderer dev

dev-web:
	pnpm --filter @lecture/web dev

check:
	cd apps/api && python3 -m compileall -q app alembic
	pnpm typecheck

backup-db:
	bash infra/vps/backup-db.sh

smoke-test:
	bash infra/vps/smoke-test.sh

# Máy GPU cho giọng đọc và đọc chữ, thuê theo giờ (infra/vast/README.md).
gpu-up gpu-status gpu-down:
	uv run --env-file .env infra/vast/gpu.py $(@:gpu-%=%)
