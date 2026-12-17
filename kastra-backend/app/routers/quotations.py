import logging
import math
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from sqlalchemy.dialects.postgresql import insert as pg_insert

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response as RawResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.dependencies import require_permission
from app.models.client import Client
from app.models.client_price import ClientPrice
from app.models.invoice import Invoice, InvoiceCharge, InvoiceItem
from app.models.organization import Organization
from app.models.product import Product
from app.models.quotation import Quotation, QuotationCharge, QuotationItem
from app.models.quotation_note import QuotationNote
from app.models.user import User
from app.schemas.common import MessageResponse, Meta, PaginatedResponse, Response
from app.schemas.organization import OrganizationOut
from app.schemas.quotation import ConvertRequest, QuotationCreate, QuotationListOut, QuotationNoteOut, QuotationOut, QuotationReopen, QuotationStatusUpdate, QuotationUpdate
from app.services.audit_service import log_for_user
from app.services.email_service import EmailDeliveryError, send_quotation_email
from app.services.pdf_service import generate_pdf
from app.utils.id_generator import next_id
from app.utils.payment_instructions import compose_default
from app.utils.plan_limits import get_limits
from app.utils.totals import calculate_totals


def _maybe_reset_counters(org) -> None:
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    reset_at = org.counters_reset_at
    if reset_at is None or (now.year > reset_at.year or now.month > reset_at.month):
        org.invoices_this_month = 0
        org.quotations_this_month = 0
        org.ocr_scans_this_month = 0
        org.ai_calls_this_month = 0
        org.counters_reset_at = now

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/quotations", tags=["quotations"])

VAT_RATE = Decimal("0.16")

_load_full = (
    selectinload(Quotation.client),
    selectinload(Quotation.items),
    selectinload(Quotation.charges),
    selectinload(Quotation.created_by_user),
)


async def _upsert_client_price(db: AsyncSession, org_id, client_id, description: str, unit_price: Decimal):
    stmt = pg_insert(ClientPrice).values(
        organization_id=org_id,
        client_id=client_id,
        description=description,
        unit_price=unit_price,
    ).on_conflict_do_update(
        index_elements=["organization_id", "client_id", "description"],
        set_={"unit_price": unit_price},
    )
    await db.execute(stmt)


async def _upsert_product(db: AsyncSession, org_id, description: str, unit_price: Decimal):
    stmt = pg_insert(Product).values(
        id=uuid.uuid4(),
        organization_id=org_id,
        name=description,
        unit_price=unit_price,
    ).on_conflict_do_update(
        index_elements=["organization_id", "name"],
        set_={"unit_price": unit_price},
    )
    await db.execute(stmt)




@router.get("", response_model=PaginatedResponse[QuotationListOut])
async def list_quotations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    client_id: uuid.UUID | None = Query(None),
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_view_quotations")),
):
    q = select(Quotation).options(selectinload(Quotation.client)).where(
        Quotation.organization_id == current_user.organization_id
    )
    if status:
        q = q.where(Quotation.status == status)
    if client_id:
        q = q.where(Quotation.client_id == client_id)
    # Widen the date-picker bounds into timestamps: comparing `created_at`
    # against a bare string makes Postgres reject the query outright, and
    # `to_date` is meant to cover the whole day the user picked.
    if from_date:
        q = q.where(Quotation.created_at >= datetime.combine(from_date, time.min, tzinfo=timezone.utc))
    if to_date:
        q = q.where(Quotation.created_at < datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc))

    total_result = await db.execute(select(func.count()).select_from(q.subquery()))
    total = total_result.scalar_one()

    q = q.order_by(Quotation.created_at.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(q)
    rows = result.scalars().all()

    return PaginatedResponse(
        data=rows,
        meta=Meta(page=page, limit=limit, total=total, pages=math.ceil(total / limit)),
    )


@router.post("", response_model=Response[QuotationOut], status_code=status.HTTP_201_CREATED)
async def create_quotation(
    payload: QuotationCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_create_quotations")),
):
    is_draft = payload.status == "draft"

    # Validate client_id if provided (required for non-drafts, optional for drafts)
    if payload.client_id:
        client = await db.get(Client, payload.client_id)
        if not client or client.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Client not found")
    elif not is_draft:
        raise HTTPException(status_code=422, detail="client_id is required")

    # Enforce plan quotation limit (drafts don't count against the limit)
    org_result = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = org_result.scalar_one_or_none()
    if org and not is_draft:
        limits = get_limits(org.plan)
        _maybe_reset_counters(org)
        cap = limits["quotations_per_month"]
        if cap != -1 and org.quotations_this_month >= cap:
            raise HTTPException(
                status_code=402,
                detail=f"Quotation limit reached ({cap}/month on {org.plan} plan). Upgrade to create more.",
            )

    qt_id = await next_id(db, "quotation", current_user.organization_id)
    totals = calculate_totals(payload.items, payload.charges, payload.discount_pct, payload.wht_pct)

    quotation = Quotation(
        id=qt_id,
        organization_id=current_user.organization_id,
        client_id=payload.client_id,
        created_by=current_user.id,
        project_description=payload.project_description,
        notes=payload.notes,
        expires_at=payload.expires_at,
        discount_pct=payload.discount_pct,
        wht_pct=payload.wht_pct,
        currency=payload.currency,
        exchange_rate=payload.exchange_rate,
        status=payload.status,
        **totals,
    )
    db.add(quotation)

    for i, item in enumerate(payload.items):
        line_total = Decimal(str(item.quantity)) * Decimal(str(item.unit_price))
        db.add(QuotationItem(
            quotation_id=qt_id,
            description=item.description,
            quantity=item.quantity,
            unit_price=item.unit_price,
            line_total=line_total,
            discount_pct=item.discount_pct,
            vat_exempt=item.vat_exempt,
            sort_order=item.sort_order if item.sort_order else i,
        ))
        await _upsert_product(db, current_user.organization_id, item.description, Decimal(str(item.unit_price)))
        if payload.client_id:
            await _upsert_client_price(db, current_user.organization_id, payload.client_id, item.description, Decimal(str(item.unit_price)))

    for i, charge in enumerate(payload.charges):
        db.add(QuotationCharge(
            quotation_id=qt_id,
            description=charge.description,
            amount=charge.amount,
            vat_exempt=charge.vat_exempt,
            sort_order=charge.sort_order if charge.sort_order else i,
        ))

    if org and not is_draft:
        org.quotations_this_month += 1

    await db.flush()
    result = await db.execute(
        select(Quotation).where(Quotation.id == qt_id).options(*_load_full)
    )
    created = result.scalar_one()
    await log_for_user(
        db, current_user, action="create", resource_type="quotation",
        resource_id=created.id,
        detail=f"Created quotation {created.id} for {created.currency} {created.grand_total:,.2f}"
               f"{' (draft)' if is_draft else ''}.",
        request=request,
    )
    return Response(data=created)


@router.get("/{quotation_id}", response_model=Response[QuotationOut])
async def get_quotation(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_view_quotations")),
):
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(*_load_full)
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    return Response(data=qt)


@router.put("/{quotation_id}", response_model=Response[QuotationOut])
async def update_quotation(
    quotation_id: str,
    payload: QuotationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_edit_quotations")),
):
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(selectinload(Quotation.items), selectinload(Quotation.charges))
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if qt.status not in ("draft", "pending"):
        raise HTTPException(status_code=400, detail="Cannot edit a declined, accepted, or converted quotation")

    if payload.client_id:
        qt.client_id = payload.client_id
    if payload.project_description is not None:
        qt.project_description = payload.project_description
    if payload.notes is not None:
        qt.notes = payload.notes
    if payload.expires_at is not None:
        qt.expires_at = payload.expires_at
    if payload.discount_pct is not None:
        qt.discount_pct = payload.discount_pct
    if payload.wht_pct is not None:
        qt.wht_pct = payload.wht_pct
    if payload.currency is not None:
        qt.currency = payload.currency.upper().strip()
    if payload.exchange_rate is not None:
        qt.exchange_rate = payload.exchange_rate

    # Determine current items/charges for recalculation
    new_items = payload.items
    new_charges = payload.charges

    if new_items is not None:
        for old_item in qt.items:
            await db.delete(old_item)
        await db.flush()
        for i, item in enumerate(new_items):
            line_total = Decimal(str(item.quantity)) * Decimal(str(item.unit_price))
            db.add(QuotationItem(
                quotation_id=quotation_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=line_total,
                discount_pct=item.discount_pct,
                vat_exempt=item.vat_exempt,
                sort_order=item.sort_order if item.sort_order else i,
            ))
            await _upsert_product(db, current_user.organization_id, item.description, Decimal(str(item.unit_price)))
            if qt.client_id:
                await _upsert_client_price(db, current_user.organization_id, qt.client_id, item.description, Decimal(str(item.unit_price)))

    if new_charges is not None:
        for old_charge in qt.charges:
            await db.delete(old_charge)
        await db.flush()
        for i, charge in enumerate(new_charges):
            db.add(QuotationCharge(
                quotation_id=quotation_id,
                description=charge.description,
                amount=charge.amount,
                vat_exempt=charge.vat_exempt,
                sort_order=charge.sort_order if charge.sort_order else i,
            ))

    if new_items is not None or new_charges is not None:
        items_for_calc = new_items if new_items is not None else qt.items
        charges_for_calc = new_charges if new_charges is not None else qt.charges
        totals = calculate_totals(items_for_calc, charges_for_calc, qt.discount_pct, qt.wht_pct)
        for k, v in totals.items():
            setattr(qt, k, v)

    await db.flush()
    db.expire(qt)
    result = await db.execute(
        select(Quotation).where(Quotation.id == quotation_id).options(*_load_full)
    )
    return Response(data=result.scalar_one())


@router.patch("/{quotation_id}/status", response_model=Response[QuotationOut])
async def update_status(
    quotation_id: str,
    payload: QuotationStatusUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_edit_quotations")),
):
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(*_load_full)
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    was_status = qt.status
    qt.status = payload.status
    if payload.status == "accepted" and qt.accepted_at is None:
        from datetime import datetime, timezone
        qt.accepted_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(qt)
    await log_for_user(
        db, current_user, action="update", resource_type="quotation",
        resource_id=qt.id,
        detail=f"Quotation {qt.id} status changed from {was_status} to {qt.status}.",
        request=request,
    )
    return Response(data=qt)


@router.post("/{quotation_id}/reopen", response_model=Response[QuotationOut])
async def reopen_quotation(
    quotation_id: str,
    request: Request,
    payload: QuotationReopen | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_edit_quotations")),
):
    """Put an expired or declined quotation back to pending with a fresh expiry.

    Also covers a pending quotation that is past its date but not yet flipped to
    'expired' by the nightly job, so there is no dead window before it runs.
    """
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(*_load_full)
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")

    now = datetime.now(timezone.utc)
    lapsed_pending = qt.status == "pending" and qt.expires_at is not None and qt.expires_at < now
    if qt.status not in ("expired", "declined") and not lapsed_pending:
        raise HTTPException(
            status_code=400,
            detail=f"Only expired or declined quotations can be reopened (this one is '{qt.status}')",
        )

    new_expiry = payload.expires_at if payload else None
    if new_expiry is not None:
        if new_expiry.tzinfo is None:
            new_expiry = new_expiry.replace(tzinfo=timezone.utc)
        if new_expiry <= now:
            raise HTTPException(status_code=400, detail="The new expiry date must be in the future")
    else:
        org = (await db.execute(
            select(Organization).where(Organization.id == current_user.organization_id)
        )).scalar_one_or_none()
        new_expiry = now + timedelta(days=(org.quotation_validity_days if org else None) or 30)

    was_status = qt.status
    was_expiry = qt.expires_at
    qt.status = "pending"
    qt.expires_at = new_expiry
    qt.decline_reason = None
    await db.flush()
    await db.refresh(qt)
    await log_for_user(
        db, current_user, action="update", resource_type="quotation",
        resource_id=qt.id,
        detail=(
            f"Quotation {qt.id} reopened (was {was_status}, expiry "
            f"{was_expiry:%Y-%m-%d} → {new_expiry:%Y-%m-%d})."
            if was_expiry else
            f"Quotation {qt.id} reopened (was {was_status}, new expiry {new_expiry:%Y-%m-%d})."
        ),
        request=request,
    )
    return Response(data=qt)


@router.post("/{quotation_id}/convert", response_model=Response[QuotationOut])
async def convert_to_invoice(
    quotation_id: str,
    payload: ConvertRequest = ConvertRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_create_invoices")),
):
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(selectinload(Quotation.items), selectinload(Quotation.charges))
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if qt.status != "accepted" or qt.converted_to_invoice:
        raise HTTPException(status_code=400, detail="Only accepted quotations can be converted")

    await db.refresh(current_user, ["organization"])
    due_date = datetime.now(timezone.utc) + timedelta(days=current_user.organization.payment_terms_days)

    qty_override = {o.sort_order: Decimal(str(o.quantity)) for o in payload.item_quantities} if payload.item_quantities else {}

    class _EffectiveItem:
        def __init__(self, item, qty):
            self.quantity = qty
            self.unit_price = item.unit_price
            self.discount_pct = item.discount_pct
            self.vat_exempt = item.vat_exempt

    effective_items = [_EffectiveItem(item, qty_override.get(item.sort_order, Decimal(str(item.quantity)))) for item in qt.items]
    totals = calculate_totals(effective_items, qt.charges, qt.discount_pct, qt.wht_pct)

    inv_id = await next_id(db, "invoice", current_user.organization_id)
    invoice = Invoice(
        id=inv_id,
        organization_id=current_user.organization_id,
        quotation_id=quotation_id,
        client_id=qt.client_id,
        lpo_number=payload.lpo_number,
        payment_instructions=compose_default(current_user.organization),
        discount_pct=qt.discount_pct,
        wht_pct=qt.wht_pct,
        currency=qt.currency,
        exchange_rate=qt.exchange_rate,
        due_date=due_date,
        **totals,
    )
    db.add(invoice)

    for item in qt.items:
        effective_qty = qty_override.get(item.sort_order, Decimal(str(item.quantity)))
        line_total = effective_qty * Decimal(str(item.unit_price))
        db.add(InvoiceItem(
            invoice_id=inv_id,
            description=item.description,
            quantity=effective_qty,
            unit_price=item.unit_price,
            line_total=line_total,
            discount_pct=item.discount_pct,
            vat_exempt=item.vat_exempt,
            sort_order=item.sort_order,
        ))
        await _upsert_product(db, current_user.organization_id, item.description, Decimal(str(item.unit_price)))
        await _upsert_client_price(db, current_user.organization_id, qt.client_id, item.description, Decimal(str(item.unit_price)))

    for charge in qt.charges:
        db.add(InvoiceCharge(
            invoice_id=inv_id,
            description=charge.description,
            amount=charge.amount,
            vat_exempt=charge.vat_exempt,
            sort_order=charge.sort_order,
        ))

    # Flush the invoice INSERT before updating the quotation's invoice_id FK
    await db.flush()

    qt.converted_to_invoice = True
    qt.invoice_id = inv_id
    await db.flush()

    result = await db.execute(
        select(Quotation).where(Quotation.id == quotation_id).options(*_load_full)
    )
    return Response(data=result.scalar_one())


@router.post("/{quotation_id}/email", response_model=MessageResponse)
async def email_quotation(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_edit_quotations")),
):
    """Send the quotation to the client by email with a PDF attachment."""
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(*_load_full)
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if not qt.client or not qt.client.email:
        raise HTTPException(status_code=400, detail="Client has no email address")

    org_res = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = org_res.scalar_one_or_none()

    doc = QuotationOut.model_validate(qt).model_dump(mode="json")
    org_data = OrganizationOut.model_validate(org).model_dump(mode="json") if org else {}
    try:
        pdf_bytes = await generate_pdf("quotation", doc, org_data)
    except Exception:
        logger.exception("PDF generation failed for quotation email %s", qt.id)
        pdf_bytes = None

    try:
        await send_quotation_email(
            client_email=qt.client.email,
            client_name=qt.client.name,
            quotation_id=qt.id,
            amount=float(qt.grand_total),
            business_name=org.name if org else "Business",
            expires_at=qt.expires_at.strftime("%d %b %Y") if qt.expires_at else None,
            pdf_bytes=pdf_bytes,
            reply_to=org.email if org else None,
            strict=True,
        )
    except EmailDeliveryError:
        raise HTTPException(status_code=502, detail="The email could not be sent. Please try again in a moment.")
    return MessageResponse(message="Quotation emailed to client")


@router.get("/{quotation_id}/pdf")
async def download_quotation_pdf(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_view_quotations")),
):
    """Generate and return quotation as a PDF file."""
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        ).options(*_load_full)
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")

    org_res = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = org_res.scalar_one_or_none()

    doc = QuotationOut.model_validate(qt).model_dump(mode="json")
    org_data = OrganizationOut.model_validate(org).model_dump(mode="json") if org else {}

    pdf_bytes = await generate_pdf("quotation", doc, org_data)
    return RawResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{quotation_id}.pdf"'},
    )


@router.get("/{quotation_id}/notes", response_model=list[QuotationNoteOut])
async def list_notes(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_view_quotations")),
):
    qt = await db.get(Quotation, quotation_id)
    if not qt or qt.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Quotation not found")
    result = await db.execute(
        select(QuotationNote)
        .where(QuotationNote.quotation_id == quotation_id)
        .options(selectinload(QuotationNote.author))
        .order_by(QuotationNote.created_at.asc())
    )
    notes = result.scalars().all()
    return [
        QuotationNoteOut(
            id=n.id, body=n.body, created_at=n.created_at,
            author_name=n.author.display_name if n.author else "",
        )
        for n in notes
    ]


class _NoteCreate(BaseModel):
    body: str


@router.post("/{quotation_id}/notes", response_model=QuotationNoteOut, status_code=201)
async def add_note(
    quotation_id: str,
    payload: _NoteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_edit_quotations")),
):
    qt = await db.get(Quotation, quotation_id)
    if not qt or qt.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Quotation not found")
    note = QuotationNote(
        id=uuid.uuid4(),
        quotation_id=quotation_id,
        organization_id=current_user.organization_id,
        created_by=current_user.id,
        body=payload.body.strip(),
    )
    db.add(note)
    await db.flush()
    await db.refresh(note, ["author"])
    return QuotationNoteOut(
        id=note.id, body=note.body, created_at=note.created_at,
        author_name=note.author.display_name if note.author else "",
    )


@router.delete("/{quotation_id}", response_model=MessageResponse)
async def delete_quotation(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("can_delete_quotations")),
):
    result = await db.execute(
        select(Quotation).where(
            Quotation.id == quotation_id,
            Quotation.organization_id == current_user.organization_id,
        )
    )
    qt = result.scalar_one_or_none()
    if not qt:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if qt.converted_to_invoice:
        raise HTTPException(status_code=400, detail="Cannot delete a converted quotation")
    await db.delete(qt)
    return MessageResponse(message="Quotation deleted")
