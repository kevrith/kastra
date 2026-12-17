"""
Public payment portal — no authentication required.
Customers use these endpoints to view and pay their invoices
via a shareable link: /pay/{invoice_id}
"""
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response as RawResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.invoice import Invoice
from app.models.mpesa_request import MpesaRequest
from app.routers.invoices import _load_full as _invoice_load_full
from app.schemas.invoice import InvoiceOut
from app.schemas.organization import OrganizationOut
from app.services.pdf_service import format_money, generate_pdf
from app.utils.payment_instructions import fill as fill_payment_text, normalize as normalize_payment_text
from app.utils.doc_links import is_valid_public_pdf_code
from app.utils.rate_limit import limiter
from app.services.mpesa_service import initiate_stk_push

router = APIRouter(prefix="/api/pay", tags=["pay"])


class PublicInvoiceOut(BaseModel):
    id: str
    business_name: str
    client_name: str
    client_email: str | None
    currency: str
    grand_total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    payment_status: str
    due_date: datetime | None
    created_at: datetime
    mpesa_configured: bool
    paystack_configured: bool
    # The business's own payment instructions, filled in. Only for links that carry the secret code.
    payment_instructions: str | None = None


class PublicMpesaRequest(BaseModel):
    phone_number: str  # 254XXXXXXXXX
    amount: float | None = None  # optional partial amount


@router.get("/{invoice_id}", response_model=PublicInvoiceOut)
# The page polls every few seconds while it waits for an M-Pesa payment, so this is generous.
@limiter.limit("60/minute")
async def get_public_invoice(
    request: Request, invoice_id: str, t: str | None = None, db: AsyncSession = Depends(get_db)
):
    """Public invoice summary. The client's email is only included for a link that carries the secret code."""
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(selectinload(Invoice.client), selectinload(Invoice.organization))
    )
    inv = result.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    amount_paid = Decimal(str(inv.amount_paid or 0))
    balance_due = Decimal(str(inv.grand_total)) - amount_paid - Decimal(str(inv.amount_credited or 0))

    org = inv.organization
    is_kes = inv.currency == "KES"
    has_code = is_valid_public_pdf_code("invoice", inv.id, t)
    stored = normalize_payment_text(inv.payment_instructions)
    # {balance} is the amount the invoice still asks for (after WHT, deposit and credits), the same figure
    # the PDF and the on-screen document use. `balance_due` above is what the page charges, which differs.
    owed = (
        Decimal(str(inv.grand_total)) - Decimal(str(inv.wht_amount or 0)) - Decimal(str(inv.deposit_amount or 0))
        - amount_paid - Decimal(str(inv.amount_credited or 0))
    )
    payment_instructions = (
        fill_payment_text(stored, inv.id, format_money(owed, inv.currency))
        if stored and has_code and inv.payment_status != "paid" else None
    )
    return PublicInvoiceOut(
        id=inv.id,
        business_name=org.name,
        client_name=inv.client.name,
        client_email=inv.client.email if has_code else None,
        currency=inv.currency,
        grand_total=inv.grand_total,
        amount_paid=amount_paid,
        balance_due=balance_due,
        payment_status=inv.payment_status,
        due_date=inv.due_date,
        created_at=inv.created_at,
        mpesa_configured=is_kes and bool(org.mpesa_consumer_key and org.mpesa_shortcode and org.mpesa_passkey),
        paystack_configured=is_kes and bool(getattr(org, "paystack_secret_key", None)),
        payment_instructions=payment_instructions,
    )


@router.get("/{invoice_id}/pdf")
@limiter.limit("20/minute;200/hour")
async def download_public_invoice_pdf(
    request: Request, invoice_id: str, t: str | None = None, db: AsyncSession = Depends(get_db)
):
    """PDF of an invoice for the customer. Needs the secret code from the link (`t`); a missing or
    wrong code looks exactly like an unknown invoice."""
    if not is_valid_public_pdf_code("invoice", invoice_id, t):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(*_invoice_load_full, selectinload(Invoice.organization))
    )
    inv = result.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    doc = InvoiceOut.model_validate(inv).model_dump(mode="json")
    org_data = OrganizationOut.model_validate(inv.organization).model_dump(mode="json")
    pdf_bytes = await generate_pdf("invoice", doc, org_data)
    return RawResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{invoice_id}.pdf"'},
    )


@router.post("/{invoice_id}/mpesa")
@limiter.limit("5/minute;20/hour")
async def public_mpesa_pay(
    request: Request,
    invoice_id: str,
    payload: PublicMpesaRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Invoice).where(Invoice.id == invoice_id).options(selectinload(Invoice.organization))
    )
    inv = result.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if inv.payment_status == "paid":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is already paid")
    if inv.currency != "KES":
        raise HTTPException(status_code=400, detail="M-Pesa payments are only available for invoices in KES.")

    org = inv.organization
    if not (org.mpesa_consumer_key and org.mpesa_shortcode and org.mpesa_passkey):
        raise HTTPException(status_code=400, detail="M-Pesa payments are not configured for this business.")

    balance_due = float(inv.grand_total) - float(inv.amount_paid or 0) - float(inv.amount_credited or 0)
    if balance_due < 1:
        raise HTTPException(status_code=400, detail="Nothing left to collect on this invoice")
    charge = payload.amount if payload.amount else balance_due

    if charge <= 0 or charge > balance_due + 0.01:
        raise HTTPException(status_code=400, detail=f"Amount must be between 1 and {balance_due:.2f}")

    checkout_request_id = await initiate_stk_push(
        phone=payload.phone_number,
        amount=int(charge),
        account_ref=invoice_id,
        description=f"Payment for {invoice_id}",
        org=inv.organization,
    )
    inv.mpesa_checkout_request_id = checkout_request_id
    db.add(MpesaRequest(invoice_id=inv.id, checkout_request_id=checkout_request_id, amount=charge))
    return {"message": "STK Push sent. Check your phone.", "checkout_request_id": checkout_request_id}
