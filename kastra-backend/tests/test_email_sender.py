"""Client-facing email shows the business as the sender, replies go to the business,
and a user-triggered send reports failure instead of pretending it worked."""
import pytest

from app.config import settings
from app.services import email_service


class _FakeResponse:
    def raise_for_status(self):
        pass


def _fake_client(captured, fail=False):
    class _Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, json=None, headers=None):
            captured["payload"] = json
            if fail:
                raise RuntimeError("sendgrid down")
            return _FakeResponse()

    return _Client


def test_sender_name_uses_the_business_name():
    assert email_service._business_sender_name("Acme Hardware") == "Acme Hardware via Kastra"


def test_sender_name_strips_characters_that_break_a_from_header():
    assert email_service._business_sender_name('Ac"me <Ltd>\n') == "Acme Ltd via Kastra"


def test_sender_name_falls_back_to_kastra_when_there_is_no_business():
    assert email_service._business_sender_name("") == "Kastra"
    assert email_service._business_sender_name(None) == "Kastra"


async def test_sendgrid_payload_carries_sender_name_and_business_reply_to(monkeypatch):
    captured = {}
    monkeypatch.setattr(email_service.httpx, "AsyncClient", _fake_client(captured))
    monkeypatch.setattr(settings, "mail_reply_to", "support@example.com")

    await email_service._send_via_sendgrid(
        "c@x.com", "Subj", "<p>hi</p>", sender_name="Acme via Kastra", reply_to="owner@acme.co.ke",
    )

    assert captured["payload"]["from"]["name"] == "Acme via Kastra"
    assert captured["payload"]["reply_to"] == {"email": "owner@acme.co.ke"}


async def test_reply_to_falls_back_to_the_global_address_when_the_business_has_none(monkeypatch):
    captured = {}
    monkeypatch.setattr(email_service.httpx, "AsyncClient", _fake_client(captured))
    monkeypatch.setattr(settings, "mail_reply_to", "support@example.com")

    await email_service._send_via_sendgrid("c@x.com", "Subj", "<p>hi</p>", reply_to=None)

    assert captured["payload"]["reply_to"] == {"email": "support@example.com"}


async def test_a_malformed_business_email_is_not_sent_as_reply_to(monkeypatch):
    captured = {}
    monkeypatch.setattr(email_service.httpx, "AsyncClient", _fake_client(captured))
    monkeypatch.setattr(settings, "mail_reply_to", "")

    await email_service._send_via_sendgrid("c@x.com", "Subj", "<p>hi</p>", reply_to="not an email")

    assert "reply_to" not in captured["payload"]


async def test_strict_send_raises_when_sendgrid_fails(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "sendgrid_api_key", "test-key")
    monkeypatch.setattr(email_service.httpx, "AsyncClient", _fake_client({}, fail=True))

    with pytest.raises(email_service.EmailDeliveryError):
        await email_service._send("c@x.com", "Subj", "<p>hi</p>", strict=True)


async def test_non_strict_send_swallows_a_sendgrid_failure(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "sendgrid_api_key", "test-key")
    monkeypatch.setattr(email_service.httpx, "AsyncClient", _fake_client({}, fail=True))

    await email_service._send("c@x.com", "Subj", "<p>hi</p>")


async def test_strict_send_raises_in_production_without_a_sendgrid_key(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "sendgrid_api_key", "")

    with pytest.raises(email_service.EmailDeliveryError):
        await email_service._send("c@x.com", "Subj", "<p>hi</p>", strict=True)


async def test_quotation_email_attaches_the_pdf_and_uses_business_identity(monkeypatch):
    sent = {}

    async def fake_send(to, subject, html, attachment=None, **kwargs):
        sent.update(attachment=attachment, **kwargs)

    monkeypatch.setattr(email_service, "_send", fake_send)

    await email_service.send_quotation_email(
        "c@x.com", "Jane", "QT-2026-001", 1000.0, "Acme",
        pdf_bytes=b"%PDF", reply_to="owner@acme.co.ke", strict=True,
    )

    assert sent["attachment"] == ("QT-2026-001.pdf", b"%PDF")
    assert sent["sender_name"] == "Acme via Kastra"
    assert sent["reply_to"] == "owner@acme.co.ke"
    assert sent["strict"] is True
