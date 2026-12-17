"""A second card payment on the same invoice (part now, the rest later) must be recorded, not crash."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.invoice import Invoice
from app.routers.paystack import _record_card_payment

_ITEMS = [{"description": "Consulting", "quantity": "10", "unit_price": "5000.00"}]


async def test_second_card_payment_is_recorded(client, auth_headers, sample_client_id, db_session):
    qt = (await client.post("/api/quotations", json={"client_id": sample_client_id, "items": _ITEMS}, headers=auth_headers)).json()["data"]["id"]
    await client.patch(f"/api/quotations/{qt}/status", json={"status": "accepted"}, headers=auth_headers)
    inv_id = (await client.post(f"/api/quotations/{qt}/convert", headers=auth_headers)).json()["data"]["invoice_id"]
    invoice = (await db_session.execute(
        select(Invoice).where(Invoice.id == inv_id).options(selectinload(Invoice.client), selectinload(Invoice.organization))
    )).scalar_one()
    total = float(invoice.grand_total)

    await _record_card_payment(db_session, invoice, 1000.0, "ref_1", "Visa ending 4242")
    await db_session.commit()
    await _record_card_payment(db_session, invoice, total - 1000.0, "ref_2", "Visa ending 4242")
    await db_session.commit()

    await db_session.refresh(invoice)
    assert float(invoice.amount_paid) == total
    assert invoice.payment_status == "paid"
