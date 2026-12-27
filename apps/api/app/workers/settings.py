from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.workers.cleanup import remove_deleted_files
from app.workers.common import RUN_TIMEOUT_SEC
from app.workers.curricula import extract_curriculum
from app.workers.reaper import reap_stale_jobs
from app.workers.runs.image import run_image
from app.workers.runs.narration import run_narration
from app.workers.runs.outline import run_outline
from app.workers.runs.slide_rewrite import run_slide_rewrite
from app.workers.runs.slides import run_slides
from app.workers.runs.video import run_video


class WorkerSettings:
    # Một hàm cho mỗi RunKind, tên là run_<kind>.
    # TODO(PR-PIPE-02): Đăng ký index_material_job (OCR tài liệu dài, đặt indexing_status).
    functions = [
        run_outline,
        run_slides,
        run_slide_rewrite,
        run_image,
        run_narration,
        run_video,
        extract_curriculum,
        remove_deleted_files,
    ]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    max_jobs = 4
    cron_jobs = [cron(reap_stale_jobs, minute=set(range(0, 60, 5)))]
    # Dài hơn thời hạn của lần chạy, để @lecture_run kịp hoàn tiền trước khi ARQ hủy job.
    job_timeout = RUN_TIMEOUT_SEC + 60
