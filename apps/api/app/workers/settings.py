from arq.connections import RedisSettings

from app.core.config import settings
from app.workers.lecture_jobs import process_lecture_job, rerender_lecture_job


class WorkerSettings:
    functions = [process_lecture_job, rerender_lecture_job]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    max_jobs = 4
    job_timeout = 1800
