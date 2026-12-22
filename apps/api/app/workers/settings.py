from arq.connections import RedisSettings

from app.core.config import settings
from app.workers.lecture_jobs import process_lecture_job, rerender_lecture_job


class WorkerSettings:
    # TODO(PR-FLOW-03): Đăng ký job cho từng loại lần chạy (bắt đầu từ outline).
    # TODO(PR-FLOW-12): Đăng ký job AI tách bảng chương trình dạy.
    # TODO(PR-PIPE-02): Đăng ký index_material_job.
    functions = [process_lecture_job, rerender_lecture_job]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    max_jobs = 4
    # TODO(PR-CORE-05): Thêm cron reap_stale_jobs chạy 5 phút/lần: thu hồi và hoàn tiền job treo quá
    # 25 phút.
    job_timeout = 1800
