"""Fixture dùng chung cho test backend. Chưa có fixture nào."""

# TODO(PR-TEST-01): Đặt os.environ ngay đầu file, trước khi import app.main: bật mock LLM, ảnh, TTS,
# OCR; STORAGE_BACKEND=local, LOCAL_STORAGE_DIR là thư mục tạm; gọi get_settings.cache_clear().
# TODO(PR-TEST-01): Fixture db_session dùng SAVEPOINT và override get_db, để commit() trong route
# vẫn được rollback sau mỗi test.
# TODO(PR-TEST-01): Fixture client (httpx.AsyncClient + ASGITransport) và test GET /health trả 200
# trong tests/test_health.py.
# TODO(PR-TEST-02): Thêm fixture normal_user và admin_user kèm header JWT.
