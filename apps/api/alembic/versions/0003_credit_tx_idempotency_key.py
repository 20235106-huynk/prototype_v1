"""Thêm credit_transactions.idempotency_key để không ghi trùng (PR-CORE-02).

Revision ID: 0003_credit_tx_idempotency_key
Revises: 0002_custom_subject_packs
Create Date: 2026-12-22 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_credit_tx_idempotency_key"
down_revision: str | None = "0002_custom_subject_packs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "credit_transactions", sa.Column("idempotency_key", sa.String(length=120), nullable=True)
    )
    op.create_index(
        "uq_credit_transactions_idempotency_key",
        "credit_transactions",
        ["idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_credit_transactions_idempotency_key", table_name="credit_transactions")
    op.drop_column("credit_transactions", "idempotency_key")
