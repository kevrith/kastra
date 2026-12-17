import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MpesaRequest(Base):
    """One STK push sent for an invoice.

    An invoice can be prompted more than once (the client taps Pay twice, the
    owner retries). Safaricom's callback only carries the checkout id, so every
    id must stay findable — otherwise a payment for an earlier prompt matches no
    invoice and the money arrives without the invoice being marked paid.
    """

    __tablename__ = "mpesa_requests"
    __table_args__ = (
        Index("ix_mpesa_requests_invoice_id", "invoice_id"),
        Index("ix_mpesa_requests_checkout_request_id", "checkout_request_id", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[str] = mapped_column(String(20), ForeignKey("invoices.id"), nullable=False)
    checkout_request_id: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
