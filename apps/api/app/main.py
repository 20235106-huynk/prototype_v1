from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.admin.views import setup_admin
from app.core import private_files
from app.core.access_log import hide_secret_paths
from app.core.config import settings
from app.core.health import check_dependencies
from app.core.redis import close_redis
from app.domains import api_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield
    await close_redis()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Web đọc tên file tải về và số giây phải chờ khi bị giới hạn từ hai header này.
    expose_headers=["Content-Disposition", "Retry-After"],
)

hide_secret_paths()

# TODO(PR-LIB-05): Gắn router /elements và PATCH /admin/elements/{id}.
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
setup_admin(app)

if settings.STORAGE_BACKEND == "local":
    storage_dir = Path(settings.LOCAL_STORAGE_DIR)
    storage_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/storage", StaticFiles(directory=str(storage_dir)), name="storage")
    app.include_router(private_files.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
async def health_check() -> JSONResponse:
    deps = await check_dependencies()
    all_ok = all(value == "ok" for value in deps.values())
    payload = {
        "status": "ok" if all_ok else "error",
        "service": settings.APP_NAME,
        **deps,
    }
    return JSONResponse(
        content=payload,
        status_code=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )
