"""Every client-facing link must carry the secret code, or the PDF button never appears for the client."""
from unittest.mock import AsyncMock, patch

from app.services import email_service
from app.utils.doc_links import public_invoice_url, public_quotation_url


async def _html_of(send_coro) -> str:
    with patch.object(email_service, "_send", new_callable=AsyncMock) as mock_send:
        await send_coro
    mock_send.assert_awaited_once()
    return mock_send.await_args.args[2]


async def test_invoice_email_links_to_the_pay_page_with_the_code():
    html = await _html_of(email_service.send_invoice_email("c@x.com", "Jane", "AW-INV-2026-001", 1000.0, "Acme"))
    assert public_invoice_url("AW-INV-2026-001") in html


async def test_quotation_email_links_to_the_public_page_with_the_code():
    html = await _html_of(email_service.send_quotation_email("c@x.com", "Jane", "AW-QT-2026-001", 1000.0, "Acme"))
    assert public_quotation_url("AW-QT-2026-001") in html


async def test_due_soon_reminder_links_with_the_code():
    html = await _html_of(email_service.send_due_soon_reminder_email("c@x.com", "AW-INV-2026-001", 1000.0, "Acme", 3))
    assert public_invoice_url("AW-INV-2026-001") in html


async def test_overdue_reminder_links_with_the_code():
    html = await _html_of(email_service.send_overdue_reminder_email("c@x.com", "AW-INV-2026-001", 1000.0, "Acme", 10))
    assert public_invoice_url("AW-INV-2026-001") in html


# ── The apps need the code to build links ────────────────────────────────────

from httpx import AsyncClient  # noqa: E402

from app.utils.doc_links import public_pdf_code  # noqa: E402

_ITEMS = [{"description": "Consulting", "quantity": "2", "unit_price": "5000.00"}]


async def _quotation_and_invoice(client: AsyncClient, auth_headers: dict, client_id: str):
    qt = (await client.post("/api/quotations", json={"client_id": client_id, "items": _ITEMS, "status": "pending"},
                            headers=auth_headers)).json()["data"]
    await client.patch(f"/api/quotations/{qt['id']}/status", json={"status": "accepted"}, headers=auth_headers)
    inv_id = (await client.post(f"/api/quotations/{qt['id']}/convert", json={}, headers=auth_headers)).json()["data"]["invoice_id"]
    return qt["id"], inv_id


async def test_owner_api_exposes_the_code_for_quotations_and_invoices(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt_id, inv_id = await _quotation_and_invoice(client, auth_headers, sample_client_id)

    qt = (await client.get(f"/api/quotations/{qt_id}", headers=auth_headers)).json()["data"]
    inv = (await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)).json()["data"]

    assert qt["public_token"] == public_pdf_code("quotation", qt_id)
    assert inv["public_token"] == public_pdf_code("invoice", inv_id)


async def test_client_portal_lists_carry_a_code_per_document(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt_id, inv_id = await _quotation_and_invoice(client, auth_headers, sample_client_id)
    portal_token = (await client.get(f"/api/clients/{sample_client_id}", headers=auth_headers)).json()["data"]["portal_token"]

    portal = (await client.get(f"/api/portal/c/{portal_token}")).json()

    assert {i["id"]: i["public_token"] for i in portal["invoices"]} == {inv_id: public_pdf_code("invoice", inv_id)}
    assert {q["id"]: q["public_token"] for q in portal["quotations"]} == {qt_id: public_pdf_code("quotation", qt_id)}
