"""Test đăng nhập, làm mới token và phân quyền admin."""

# TODO(PR-TEST-02): Đăng nhập đúng và sai mật khẩu; register trả 403 khi tắt đăng ký công khai.
# TODO(PR-TEST-02): refresh_token cấp được token mới; đưa access_token vào ô refresh_token thì 401.
# TODO(PR-TEST-02): User thường gọi /api/v1/admin/users bị 403; user bị khóa gọi /auth/me hoặc mở
# SSE bằng ?token= bị chặn.
