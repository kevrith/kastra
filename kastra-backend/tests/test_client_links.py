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
