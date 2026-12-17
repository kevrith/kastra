"""Every M-Pesa prompt must stay traceable, so a late or second payment is never orphaned."""
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient
from sqlalchemy import select, update

from app.models.invoice import Invoice
from app.models.mpesa_request import MpesaRequest
from app.models.organization import Organization

_ITEMS = [{"description": "Consulting", "quantity": "10", "unit_price": "5000.00"}]  # 50,000 + VAT


async def _invoice(client, auth_headers, client_id) -> str:
    qt = (await client.post("/api/quotations", json={"client_id": client_id, "items": _ITEMS}, headers=auth_headers)).json()["data"]["id"]
    await client.patch(f"/api/quotations/{qt}/status", json={"status": "accepted"}, headers=auth_headers)
    return (await client.post(f"/api/quotations/{qt}/convert", headers=auth_headers)).json()["data"]["invoice_id"]


async def _give_org_mpesa(db_session):
    await db_session.execute(update(Organization).values(mpesa_consumer_key="k", mpesa_shortcode="174379", mpesa_passkey="p"))
    await db_session.commit()


def _callback(checkout_id: str, amount: float, receipt: str = "RCP1") -> dict:
    return {"Body": {"stkCallback": {
        "ResultCode": 0, "CheckoutRequestID": checkout_id,
        "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": receipt}]},
    }}}


async def _public_push(client, inv_id, checkout_id, phone="254700000001"):
    with patch("app.routers.pay.initiate_stk_push", new=AsyncMock(return_value=checkout_id)):
        resp = await client.post(f"/api/pay/{inv_id}/mpesa", json={"phone_number": phone})
    assert resp.status_code == 200, resp.text


async def _status(client, auth_headers, inv_id) -> dict:
    return (await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)).json()["data"]


async def _stored(db_session, inv_id) -> Invoice:
    """The invoice as saved. (Reading it back through the API would lazy-load on the test's shared session.)"""
    result = await db_session.execute(select(Invoice).where(Invoice.id == inv_id).execution_options(populate_existing=True))
    return result.scalar_one()


async def test_second_prompt_does_not_orphan_the_first_payment(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_FIRST")
    await _public_push(client, inv_id, "ws_CO_SECOND")  # client tapped Pay again

    resp = await client.post("/api/mpesa/callback", json=_callback("ws_CO_FIRST", total))

    assert resp.status_code == 200
    inv = await _stored(db_session, inv_id)
    assert inv.payment_status == "paid"
    assert float(inv.amount_paid) == total


async def test_each_public_prompt_is_recorded(client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    await _public_push(client, inv_id, "ws_CO_A")
    await _public_push(client, inv_id, "ws_CO_B")

    rows = (await db_session.execute(select(MpesaRequest).where(MpesaRequest.invoice_id == inv_id))).scalars().all()

    assert sorted(r.checkout_request_id for r in rows) == ["ws_CO_A", "ws_CO_B"]
    inv = (await db_session.execute(select(Invoice).where(Invoice.id == inv_id))).scalar_one()
    assert inv.mpesa_checkout_request_id == "ws_CO_B"  # legacy column still tracks the latest


async def test_owner_prompt_is_recorded(client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    with patch("app.routers.invoices.initiate_stk_push", new=AsyncMock(return_value="ws_CO_OWNER")):
        resp = await client.post(f"/api/invoices/{inv_id}/mpesa-pay", json={"phone_number": "254700000001"}, headers=auth_headers)
    assert resp.status_code == 200, resp.text

    rows = (await db_session.execute(select(MpesaRequest).where(MpesaRequest.invoice_id == inv_id))).scalars().all()

    assert [r.checkout_request_id for r in rows] == ["ws_CO_OWNER"]


async def test_callback_still_finds_invoices_prompted_before_the_migration(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await db_session.execute(update(Invoice).where(Invoice.id == inv_id).values(mpesa_checkout_request_id="ws_CO_LEGACY"))
    await db_session.commit()

    await client.post("/api/mpesa/callback", json=_callback("ws_CO_LEGACY", total))

    assert (await _stored(db_session, inv_id)).payment_status == "paid"


async def test_callback_for_unknown_checkout_id_is_accepted_and_changes_nothing(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    resp = await client.post("/api/mpesa/callback", json=_callback("ws_CO_NOBODY", 100.0))

    assert resp.status_code == 200
    assert resp.json()["ResultCode"] == 0
    assert (await _stored(db_session, inv_id)).payment_status == "unpaid"


async def test_a_repeated_callback_is_not_counted_twice(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    """Safaricom re-sends a callback when it thinks ours failed; the money only arrived once."""
    from app.models.invoice_payment import InvoicePayment

    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    await _public_push(client, inv_id, "ws_CO_ONCE")

    first = await client.post("/api/mpesa/callback", json=_callback("ws_CO_ONCE", 1000))
    again = await client.post("/api/mpesa/callback", json=_callback("ws_CO_ONCE", 1000))

    assert first.status_code == again.status_code == 200
    inv = await _stored(db_session, inv_id)
    assert float(inv.amount_paid) == 1000
    assert inv.payment_status == "partial"
    payments = (await db_session.execute(select(InvoicePayment).where(InvoicePayment.invoice_id == inv_id))).scalars().all()
    assert len(payments) == 1


async def test_a_second_real_payment_on_the_same_invoice_is_added(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    """Part payment, then the rest: each M-Pesa receipt counts once, and nothing crashes."""
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_P1")
    await client.post("/api/mpesa/callback", json=_callback("ws_CO_P1", 1000, receipt="RCP1"))
    await _public_push(client, inv_id, "ws_CO_P2")

    resp = await client.post("/api/mpesa/callback", json=_callback("ws_CO_P2", total - 1000, receipt="RCP2"))

    assert resp.status_code == 200
    inv = await _stored(db_session, inv_id)
    assert float(inv.amount_paid) == total
    assert inv.payment_status == "paid"


async def test_owner_prompt_asks_for_the_balance_not_the_full_total(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_PART")
    await client.post("/api/mpesa/callback", json=_callback("ws_CO_PART", 1000, receipt="RCPX"))

    mock = AsyncMock(return_value="ws_CO_OWNER2")
    with patch("app.routers.invoices.initiate_stk_push", new=mock):
        resp = await client.post(f"/api/invoices/{inv_id}/mpesa-pay", json={"phone_number": "254700000001"}, headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert mock.await_args.kwargs["amount"] == int(total - 1000)


async def test_under_one_shilling_left_counts_as_paid(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    """M-Pesa cannot take cents, so a leftover under KSh 1 settles the invoice."""
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_CENTS")

    await client.post("/api/mpesa/callback", json=_callback("ws_CO_CENTS", total - 0.5, receipt="RCPC"))

    assert (await _stored(db_session, inv_id)).payment_status == "paid"


async def test_one_shilling_or_more_left_stays_partial(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_ONE")

    await client.post("/api/mpesa/callback", json=_callback("ws_CO_ONE", total - 1, receipt="RCPD"))

    assert (await _stored(db_session, inv_id)).payment_status == "partial"


async def test_pay_page_will_not_prompt_for_under_one_shilling(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)
    await _give_org_mpesa(db_session)
    total = float((await _status(client, auth_headers, inv_id))["grand_total"])
    await _public_push(client, inv_id, "ws_CO_LEFT")
    await client.post("/api/mpesa/callback", json=_callback("ws_CO_LEFT", total - 0.5, receipt="RCPE"))

    with patch("app.routers.pay.initiate_stk_push", new=AsyncMock(return_value="ws_CO_X")) as stk:
        resp = await client.post(f"/api/pay/{inv_id}/mpesa", json={"phone_number": "254700000001"})

    assert resp.status_code == 400
    stk.assert_not_awaited()
