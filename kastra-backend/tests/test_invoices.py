from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import unquote

from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ITEMS = [
    {"description": "Consulting", "quantity": "10", "unit_price": "5000.00"},
]


async def _setup_invoice(client, auth_headers, sample_client_id) -> str:
    """Create an accepted quotation, convert to invoice, return invoice ID."""
    qt_resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": _ITEMS,
    }, headers=auth_headers)
    qt_id = qt_resp.json()["data"]["id"]

    await client.patch(f"/api/quotations/{qt_id}/status", json={"status": "accepted"}, headers=auth_headers)
    conv_resp = await client.post(f"/api/quotations/{qt_id}/convert", headers=auth_headers)
    return conv_resp.json()["data"]["invoice_id"]


_ISO_NOW = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def test_list_invoices_empty(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/api/invoices", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body


async def test_list_invoices_contains_created(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get("/api/invoices", headers=auth_headers)
    assert resp.status_code == 200
    ids = [i["id"] for i in resp.json()["data"]]
    assert inv_id in ids


async def test_list_invoices_filter_payment_status(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get("/api/invoices?payment_status=unpaid", headers=auth_headers)
    assert resp.status_code == 200
    assert all(i["payment_status"] == "unpaid" for i in resp.json()["data"])


async def test_list_invoices_filter_by_client(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/invoices?client_id={sample_client_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert all(i["client"]["id"] == sample_client_id for i in resp.json()["data"])


# ---------------------------------------------------------------------------
# Get detail
# ---------------------------------------------------------------------------

async def test_get_invoice(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["id"] == inv_id
    assert data["payment_status"] == "unpaid"
    assert data["payment_detail"] is None
    assert len(data["items"]) == 1


async def test_get_invoice_totals(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """10 × 5000 = 50000 subtotal, 8000 vat, 58000 grand."""
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)
    data = resp.json()["data"]
    assert Decimal(data["subtotal"]) == Decimal("50000.00")
    assert Decimal(data["vat_amount"]) == Decimal("8000.00")
    assert Decimal(data["grand_total"]) == Decimal("58000.00")


async def test_get_invoice_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/api/invoices/INV-9999-999", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Mark paid
# ---------------------------------------------------------------------------

async def test_mark_paid_cash(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.patch(f"/api/invoices/{inv_id}/mark-paid", json={
        "payment_method": "cash",
        "payment_date": _ISO_NOW,
        "notes": "Paid at office",
    }, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["payment_status"] == "paid"
    assert data["payment_method"] == "cash"
    assert data["payment_detail"] is not None
    assert data["payment_detail"]["payment_method"] == "cash"
    assert data["payment_detail"]["notes"] == "Paid at office"


async def test_mark_paid_bank_transfer(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.patch(f"/api/invoices/{inv_id}/mark-paid", json={
        "payment_method": "bank",
        "payment_date": _ISO_NOW,
        "transaction_id": "TXN-ABC-123",
    }, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["payment_detail"]["transaction_id"] == "TXN-ABC-123"


async def test_mark_paid_mpesa_with_receipt(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.patch(f"/api/invoices/{inv_id}/mark-paid", json={
        "payment_method": "mpesa",
        "payment_date": _ISO_NOW,
        "mpesa_receipt_number": "QHR6XXXXXXX",
    }, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["payment_detail"]["mpesa_receipt_number"] == "QHR6XXXXXXX"


async def test_cannot_mark_paid_twice(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    payload = {"payment_method": "cash", "payment_date": _ISO_NOW}
    await client.patch(f"/api/invoices/{inv_id}/mark-paid", json=payload, headers=auth_headers)
    resp = await client.patch(f"/api/invoices/{inv_id}/mark-paid", json=payload, headers=auth_headers)
    assert resp.status_code == 400


async def test_mark_paid_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.patch("/api/invoices/INV-9999-999/mark-paid", json={
        "payment_method": "cash",
        "payment_date": _ISO_NOW,
    }, headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Send reminder
# ---------------------------------------------------------------------------

async def test_send_reminder_returns_whatsapp_url(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.post(f"/api/invoices/{inv_id}/remind", headers=auth_headers)
    assert resp.status_code == 200
    message = resp.json()["message"]
    assert message.startswith("https://wa.me/")
    assert inv_id in message
    from app.utils.doc_links import public_invoice_url

    assert public_invoice_url(inv_id) in unquote(message)


async def test_send_reminder_increments_counter(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    await client.post(f"/api/invoices/{inv_id}/remind", headers=auth_headers)
    await client.post(f"/api/invoices/{inv_id}/remind", headers=auth_headers)
    resp = await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)
    assert resp.json()["data"]["reminders_sent"] == 2


async def test_send_reminder_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.post("/api/invoices/INV-9999-999/remind", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Client history updates after invoice
# ---------------------------------------------------------------------------

async def test_client_history_reflects_invoice(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _setup_invoice(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/clients/{sample_client_id}/history", headers=auth_headers)
    stats = resp.json()["data"]
    assert stats["invoice_count"] == 1
    assert stats["unpaid_count"] == 1
    assert stats["paid_count"] == 0
    assert Decimal(stats["total_billed"]) == Decimal("58000.00")


async def test_client_history_after_payment(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    await client.patch(f"/api/invoices/{inv_id}/mark-paid", json={
        "payment_method": "cash",
        "payment_date": _ISO_NOW,
    }, headers=auth_headers)
    resp = await client.get(f"/api/clients/{sample_client_id}/history", headers=auth_headers)
    stats = resp.json()["data"]
    assert stats["paid_count"] == 1
    assert stats["unpaid_count"] == 0


# ---------------------------------------------------------------------------
# Auth required
# ---------------------------------------------------------------------------

async def test_requires_auth_list(client: AsyncClient):
    resp = await client.get("/api/invoices")
    assert resp.status_code in (401, 403)


async def test_requires_auth_get(client: AsyncClient):
    resp = await client.get("/api/invoices/INV-2026-001")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# PDF download
# ---------------------------------------------------------------------------

def _assert_is_pdf(resp, filename: str):
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == f'attachment; filename="{filename}.pdf"'
    assert resp.content.startswith(b"%PDF")


async def test_owner_invoice_pdf_downloads(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)

    resp = await client.get(f"/api/invoices/{inv_id}/pdf", headers=auth_headers)

    _assert_is_pdf(resp, inv_id)


async def test_public_invoice_pdf_needs_no_auth(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)

    from app.utils.doc_links import public_pdf_code

    code = public_pdf_code("invoice", inv_id)
    resp = await client.get(f"/api/pay/{inv_id}/pdf", params={"t": code})  # no auth headers

    _assert_is_pdf(resp, inv_id)


async def test_public_invoice_pdf_without_code_is_404(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)

    resp = await client.get(f"/api/pay/{inv_id}/pdf")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Invoice not found"


async def test_public_invoice_pdf_with_wrong_or_overlong_code_is_404(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)

    for bad in ("wrong", "", "A" * 5000):
        resp = await client.get(f"/api/pay/{inv_id}/pdf", params={"t": bad})
        assert resp.status_code == 404, bad
        assert resp.json()["detail"] == "Invoice not found"


async def test_public_invoice_pdf_rejects_a_quotation_code_and_another_invoices_code(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from app.utils.doc_links import public_pdf_code

    first = await _setup_invoice(client, auth_headers, sample_client_id)
    second = await _setup_invoice(client, auth_headers, sample_client_id)

    for code in (public_pdf_code("quotation", first), public_pdf_code("invoice", second)):
        resp = await client.get(f"/api/pay/{first}/pdf", params={"t": code})
        assert resp.status_code == 404


async def test_public_invoice_pdf_unknown_id_404(client: AsyncClient):
    resp = await client.get("/api/pay/INV-NOPE-0000/pdf")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Invoice not found"


async def test_public_invoice_pdf_is_rate_limited(client: AsyncClient, monkeypatch):
    """Rendering a PDF is expensive and this route needs no login."""
    from app.utils.rate_limit import limiter

    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    try:
        codes = [(await client.get("/api/pay/INV-NOPE-0000/pdf")).status_code for _ in range(25)]
    finally:
        limiter.reset()

    assert codes[0] == 404
    assert 429 in codes


# ---------------------------------------------------------------------------
# Payment instructions: each invoice stores its own text
# ---------------------------------------------------------------------------

_TILL_DEFAULT = "M-Pesa Till: 98765\nUse reference: {reference}"


async def _set_till(client, headers, till="98765"):
    resp = await client.put("/api/organization", json={"payment_till": till}, headers=headers)
    assert resp.status_code == 200, resp.text


async def _new_invoice(client, headers, client_id, **extra):
    resp = await client.post("/api/invoices", json={"client_id": client_id, "items": _ITEMS, **extra}, headers=headers)
    return resp


async def test_new_invoice_snapshots_org_default(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _set_till(client, auth_headers)
    resp = await _new_invoice(client, auth_headers, sample_client_id)
    assert resp.status_code == 201, resp.text
    assert resp.json()["data"]["payment_instructions"] == _TILL_DEFAULT


async def test_changing_default_later_does_not_rewrite_invoice(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    await _set_till(client, auth_headers, "98765")
    inv_id = (await _new_invoice(client, auth_headers, sample_client_id)).json()["data"]["id"]
    await _set_till(client, auth_headers, "11111")
    got = (await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)).json()["data"]
    assert got["payment_instructions"] == _TILL_DEFAULT


async def test_invoice_override_is_stored(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _set_till(client, auth_headers)
    resp = await _new_invoice(client, auth_headers, sample_client_id, payment_instructions="Pay cash on site")
    assert resp.json()["data"]["payment_instructions"] == "Pay cash on site"


async def test_blank_override_means_builtin_wording(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _set_till(client, auth_headers)
    resp = await _new_invoice(client, auth_headers, sample_client_id, payment_instructions="   ")
    assert resp.status_code == 201, resp.text
    assert resp.json()["data"]["payment_instructions"] is None


async def test_override_over_1500_chars_is_rejected(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    resp = await _new_invoice(client, auth_headers, sample_client_id, payment_instructions="x" * 1501)
    assert resp.status_code == 422


async def test_largest_possible_org_default_still_creates_an_invoice(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    """Every field at its limit: the form prefills this text, so it must always be accepted back."""
    full = "x" * 100
    await client.put("/api/organization", json={
        "payment_paybill": full, "payment_paybill_account": full, "payment_till": full,
        "payment_bank_name": full, "payment_bank_account_name": full, "payment_bank_account_number": full,
        "payment_extra_text": "y" * 500,
    }, headers=auth_headers)
    default = (await client.get("/api/organization", headers=auth_headers)).json()["data"]["payment_instructions_default"]
    assert len(default) > 1000

    resp = await _new_invoice(client, auth_headers, sample_client_id, payment_instructions=default)

    assert resp.status_code == 201, resp.text
    assert resp.json()["data"]["payment_instructions"] == default


async def test_converted_invoice_gets_org_default(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _set_till(client, auth_headers)
    inv_id = await _setup_invoice(client, auth_headers, sample_client_id)
    got = (await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)).json()["data"]
    assert got["payment_instructions"] == _TILL_DEFAULT


async def test_org_without_default_leaves_invoice_text_empty(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    resp = await _new_invoice(client, auth_headers, sample_client_id)
    assert resp.json()["data"]["payment_instructions"] is None
