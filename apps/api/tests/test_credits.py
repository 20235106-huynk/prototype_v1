"""Test sổ cái credit: trừ đồng thời và hoàn tiền."""

# TODO(PR-TEST-03): User có 30 credit, 2 AsyncSession riêng cùng trừ 25 (asyncio.gather): đúng 1 bên
# thành công (còn 5), bên kia 402.
# TODO(PR-TEST-03): refund_for_job cộng đúng số tiền và ghi giao dịch JOB_REFUND khớp số dư.
# TODO(PR-TEST-03): adjust_credits với amount = 0 trả 400. Không viết test cho
# estimate_upgrade_delta.
# TODO(PR-CORE-02): Gọi refund_for_job 2 lần cùng khóa (nối tiếp và song song) chỉ cộng 1 lần; khác
# khóa trên cùng job thì ghi cả hai.
