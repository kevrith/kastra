"""The payment receipt email takes the invoice PDF, as both payment callbacks pass it."""
from app.services import email_service


async def test_receipt_email_attaches_the_pdf(monkeypatch):
    sent = {}

    async def fake_send(to, subject, html, attachment=None, **kwargs):
        sent.update(to=to, subject=subject, attachment=attachment)

    monkeypatch.setattr(email_service, "_send", fake_send)

    await email_service.send_receipt_email(
        client_email="jane@example.com",
        client_name="Jane",
        invoice_id="INV-2026-001",
        amount_paid=500.0,
        business_name="Acme",
        receipt_ref="QWE123",
        pdf_bytes=b"%PDF-1.4 fake",
    )

    assert sent["to"] == "jane@example.com"
    assert sent["attachment"] == ("INV-2026-001.pdf", b"%PDF-1.4 fake")


async def test_receipt_email_still_sends_when_the_pdf_could_not_be_made(monkeypatch):
    sent = {}

    async def fake_send(to, subject, html, attachment=None, **kwargs):
        sent.update(to=to, attachment=attachment)

    monkeypatch.setattr(email_service, "_send", fake_send)

    await email_service.send_receipt_email(
        client_email="jane@example.com", client_name="Jane", invoice_id="INV-2026-001",
        amount_paid=500.0, business_name="Acme", pdf_bytes=None,
    )

    assert sent == {"to": "jane@example.com", "attachment": None}
