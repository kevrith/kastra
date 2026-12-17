"""track every M-Pesa STK push sent for an invoice

Revision ID: mpr001_mpesa_requests
Revises: apv001_approvals
Create Date: 2026-12-17 00:00:00.000000

invoices.mpesa_checkout_request_id only held the latest prompt, so a second
prompt orphaned the first: if the client paid the first one, the callback found
no invoice. Every prompt now gets a row here. The old column is kept (and still
written) so prompts sent before this release keep matching.
"""
import sqlalchemy as sa
from alembic import op

revision = "mpr001_mpesa_requests"
down_revision = "apv001_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mpesa_requests",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("invoice_id", sa.String(20), sa.ForeignKey("invoices.id"), nullable=False),
        sa.Column("checkout_request_id", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(15, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_mpesa_requests_invoice_id", "mpesa_requests", ["invoice_id"])
    op.create_index("ix_mpesa_requests_checkout_request_id", "mpesa_requests", ["checkout_request_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_mpesa_requests_checkout_request_id", table_name="mpesa_requests")
    op.drop_index("ix_mpesa_requests_invoice_id", table_name="mpesa_requests")
    op.drop_table("mpesa_requests")
