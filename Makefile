.PHONY: env up down prod-up prod-down logs migrate seed-admin dev-api dev-worker dev-renderer dev-web check

env:
	cp -n .env.example .env || true

up: env
	docker compose up --build

down:
	docker compose down

prod-up: env
	docker compose -f docker-compose.prod.yml up -d --build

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

dev-renderer:
	pnpm --filter @lecture/renderer dev

dev-web:
	pnpm --filter @lecture/web dev

# TODO(PR-OPS-03): Thêm CI .github/workflows/ci.yml (backend, web + renderer, compose config)
# và commit pnpm-lock.yaml, apps/api/uv.lock.
check:
	cd apps/api && python3 -m compileall -q app alembic
	pnpm typecheck

# TODO(PR-OPS-04): Thêm target backup-db chạy infra/vps/backup-db.sh (pg_dump -Fc, đẩy lên R2,
# xóa bản cũ hơn BACKUP_RETENTION_DAYS, mặc định 14 ngày).

# TODO(PR-OPS-06): Thêm target smoke-test chạy infra/vps/smoke-test.sh (web, /health, packs,
# đăng nhập, credits) để kiểm tra sau mỗi lần deploy.
