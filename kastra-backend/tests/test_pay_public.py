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
