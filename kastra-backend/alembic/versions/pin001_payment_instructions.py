"""payment instructions on organizations and invoices

Revision ID: pin001_payment_instructions
Revises: mpr001_mpesa_requests
Create Date: 2026-12-17 00:00:00.000000

Organizations store structured payment details plus free text; every new invoice stores a
snapshot of the text it should show (invoices.payment_instructions). Existing invoices are
left NULL and keep rendering the built-in wording.
"""
import sqlalchemy as sa
from alembic import op

revision = "pin001_payment_instructions"
down_revision = "mpr001_mpesa_requests"
branch_labels = None
depends_on = None

_ORG_SHORT = (
    "payment_paybill",
    "payment_paybill_account",
    "payment_till",
    "payment_bank_name",
    "payment_bank_account_name",
    "payment_bank_account_number",
)


def upgrade() -> None:
    for name in _ORG_SHORT:
        op.add_column("organizations", sa.Column(name, sa.String(100), nullable=True))
    op.add_column("organizations", sa.Column("payment_extra_text", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("payment_instructions", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("invoices", "payment_instructions")
    op.drop_column("organizations", "payment_extra_text")
    for name in reversed(_ORG_SHORT):
        op.drop_column("organizations", name)
