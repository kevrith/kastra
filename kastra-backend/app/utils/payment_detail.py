"""An invoice has one payment-detail row (the latest payment); later payments update it."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.invoice import PaymentDetail


async def save_payment_detail(db: AsyncSession, invoice_id: str, **fields) -> PaymentDetail:
    """Create the invoice's payment-detail row, or update it when an earlier payment made one.

    The table allows one row per invoice, so inserting a second one (a part payment
    followed by the rest) fails. Every payment is kept in full in `invoice_payments`.
    """
    existing = (await db.execute(select(PaymentDetail).where(PaymentDetail.invoice_id == invoice_id))).scalar_one_or_none()
    if existing is None:
        existing = PaymentDetail(invoice_id=invoice_id)
        db.add(existing)
    for name, value in fields.items():
        setattr(existing, name, value)
    return existing
