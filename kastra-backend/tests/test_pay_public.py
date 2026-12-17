"""The public pay endpoints need only an invoice number, so they must not leak PII or be free to hammer."""
import pytest
from httpx import AsyncClient

from app.utils.doc_links import public_pdf_code
from app.utils.rate_limit import limiter

_ITEMS = [{"description": "Consulting", "quantity": "10", "unit_price": "5000.00"}]


async def _invoice(client, auth_headers, client_id) -> str:
    qt = (await client.post("/api/quotations", json={"client_id": client_id, "items": _ITEMS}, headers=auth_headers)).json()["data"]["id"]
    await client.patch(f"/api/quotations/{qt}/status", json={"status": "accepted"}, headers=auth_headers)
    return (await client.post(f"/api/quotations/{qt}/convert", headers=auth_headers)).json()["data"]["invoice_id"]


@pytest.fixture
def limits_on(monkeypatch):
    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    yield
    limiter.reset()


# ── Client email is only for someone holding the secret code ─────────────────

async def test_page_hides_client_email_without_the_code(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    page = (await client.get(f"/api/pay/{inv_id}")).json()

    assert page["client_email"] is None
    assert page["client_name"] == "Acme Corp"  # the rest of the page still works for old links
    assert page["grand_total"]


async def test_page_hides_client_email_with_a_wrong_code(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    resp = await client.get(f"/api/pay/{inv_id}", params={"t": "wrong"})

    assert resp.status_code == 200
    assert resp.json()["client_email"] is None


async def test_page_shows_client_email_with_the_right_code(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["client_email"] == "acme@example.com"


# ── Payment instructions are only for someone holding the secret code ────────

async def _invoice_with_instructions(client, auth_headers, client_id, text=None) -> str:
    body = {"client_id": client_id, "items": _ITEMS}
    if text is not None:
        body["payment_instructions"] = text
    return (await client.post("/api/invoices", json=body, headers=auth_headers)).json()["data"]["id"]


async def test_page_shows_filled_instructions_with_the_right_code(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    await client.put("/api/organization", json={"payment_till": "98765"}, headers=auth_headers)
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["payment_instructions"] == f"M-Pesa Till: 98765\nUse reference: {inv_id}"


async def test_page_fills_the_current_balance(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _invoice_with_instructions(client, auth_headers, sample_client_id, "Owing {balance}")

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["payment_instructions"] == f"Owing KSh {float(page['balance_due']):,.2f}"


async def test_page_balance_placeholder_matches_the_invoice_balance_with_withholding_tax(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    body = {"client_id": sample_client_id, "items": _ITEMS, "wht_pct": "2", "payment_instructions": "Owing {balance}"}
    inv_id = (await client.post("/api/invoices", json=body, headers=auth_headers)).json()["data"]["id"]
    invoice = (await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)).json()["data"]
    assert float(invoice["balance_due"]) < float(invoice["grand_total"])

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["payment_instructions"] == f"Owing KSh {float(invoice['balance_due']):,.2f}"


async def test_page_hides_instructions_without_the_code(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    inv_id = await _invoice_with_instructions(client, auth_headers, sample_client_id, "Till 98765")

    bare = await client.get(f"/api/pay/{inv_id}")
    wrong = await client.get(f"/api/pay/{inv_id}", params={"t": "wrong"})

    for resp in (bare, wrong):
        assert resp.status_code == 200
        assert resp.json()["payment_instructions"] is None
        assert resp.json()["grand_total"]  # the rest of the page still works


async def test_page_has_no_instructions_when_the_invoice_has_none(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    inv_id = await _invoice_with_instructions(client, auth_headers, sample_client_id)

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["payment_instructions"] is None


async def test_page_has_no_instructions_once_the_invoice_is_paid(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    inv_id = await _invoice_with_instructions(client, auth_headers, sample_client_id, "Till 98765")
    paid = await client.patch(
        f"/api/invoices/{inv_id}/mark-paid",
        json={"payment_method": "cash", "payment_date": "2026-12-17T00:00:00Z"},
        headers=auth_headers,
    )
    assert paid.status_code == 200, paid.text

    page = (await client.get(f"/api/pay/{inv_id}", params={"t": public_pdf_code("invoice", inv_id)})).json()

    assert page["payment_status"] == "paid"
    assert page["payment_instructions"] is None


# ── Rate limits ───────────────────────────────────────────────────────────────

async def test_pay_page_is_rate_limited(client: AsyncClient, limits_on):
    codes = [(await client.get("/api/pay/INV-NOPE-0000")).status_code for _ in range(70)]

    assert codes[0] == 404
    assert 429 in codes
    assert codes.index(429) >= 60  # the page polls every 4s while waiting for M-Pesa; real use must fit


async def test_mpesa_prompt_endpoint_is_rate_limited(client: AsyncClient, limits_on):
    codes = [
        (await client.post("/api/pay/INV-NOPE-0000/mpesa", json={"phone_number": "254700000001"})).status_code
        for _ in range(8)
    ]

    assert codes[0] == 404
    assert 429 in codes
    assert codes.index(429) == 5  # 5 per minute


async def test_card_initialize_endpoint_is_rate_limited(client: AsyncClient, limits_on):
    codes = [
        (await client.post("/api/paystack/initialize", json={"invoice_id": "INV-NOPE-0000", "email": "a@b.co"})).status_code
        for _ in range(14)
    ]

    assert codes[0] == 404
    assert 429 in codes
    assert codes.index(429) == 10  # 10 per minute
