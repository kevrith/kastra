"""The Email button on an invoice or quotation: replies go to the business, and a
failed send is reported to the user instead of answering 200."""
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient

from app.services.email_service import EmailDeliveryError

_ITEMS = [{"description": "Work", "quantity": 1, "unit_price": 1000}]


async def _set_business_email(client: AsyncClient, headers: dict, email: str) -> None:
    resp = await client.put("/api/organization", json={"email": email}, headers=headers)
    assert resp.status_code == 200, resp.text


async def _invoice(client: AsyncClient, headers: dict, client_id: str) -> str:
    resp = await client.post("/api/invoices", json={"client_id": client_id, "items": _ITEMS}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def _quotation(client: AsyncClient, headers: dict, client_id: str) -> str:
    resp = await client.post("/api/quotations", json={"client_id": client_id, "items": _ITEMS}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def test_invoice_email_replies_to_the_business_and_is_strict(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    await _set_business_email(client, auth_headers, "owner@acme.co.ke")
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    with patch("app.routers.invoices.send_invoice_email", new_callable=AsyncMock) as send:
        resp = await client.post(f"/api/invoices/{inv_id}/email", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert send.await_args.kwargs["reply_to"] == "owner@acme.co.ke"
    assert send.await_args.kwargs["strict"] is True


async def test_invoice_email_failure_is_reported_not_swallowed(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    inv_id = await _invoice(client, auth_headers, sample_client_id)

    with patch(
        "app.routers.invoices.send_invoice_email",
        new_callable=AsyncMock, side_effect=EmailDeliveryError("boom"),
    ):
        resp = await client.post(f"/api/invoices/{inv_id}/email", headers=auth_headers)

    assert resp.status_code == 502
    assert "could not be sent" in resp.json()["detail"]


async def test_quotation_email_replies_to_the_business_and_is_strict(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    await _set_business_email(client, auth_headers, "owner@acme.co.ke")
    qt_id = await _quotation(client, auth_headers, sample_client_id)

    with patch("app.routers.quotations.send_quotation_email", new_callable=AsyncMock) as send:
        resp = await client.post(f"/api/quotations/{qt_id}/email", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert send.await_args.kwargs["reply_to"] == "owner@acme.co.ke"
    assert send.await_args.kwargs["strict"] is True


async def test_quotation_email_failure_is_reported_not_swallowed(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt_id = await _quotation(client, auth_headers, sample_client_id)

    with patch(
        "app.routers.quotations.send_quotation_email",
        new_callable=AsyncMock, side_effect=EmailDeliveryError("boom"),
    ):
        resp = await client.post(f"/api/quotations/{qt_id}/email", headers=auth_headers)

    assert resp.status_code == 502
