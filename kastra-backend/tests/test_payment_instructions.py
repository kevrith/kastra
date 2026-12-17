"""Payment instructions: composing the organization default and filling placeholders."""
from types import SimpleNamespace

from app.utils.payment_instructions import compose_default, fill, normalize


def _org(**kw):
    fields = dict(
        payment_paybill=None, payment_paybill_account=None, payment_till=None,
        payment_bank_name=None, payment_bank_account_name=None,
        payment_bank_account_number=None, payment_extra_text=None,
    )
    fields.update(kw)
    return SimpleNamespace(**fields)


def test_paybill_with_account_then_reference_line():
    org = _org(payment_paybill="123456", payment_paybill_account="INV")
    assert compose_default(org) == "M-Pesa Paybill: 123456, Account: INV\nUse reference: {reference}"


def test_till_only():
    assert compose_default(_org(payment_till="98765")) == "M-Pesa Till: 98765\nUse reference: {reference}"


def test_bank_with_all_three_parts():
    org = _org(payment_bank_name="KCB", payment_bank_account_name="Acme Ltd", payment_bank_account_number="1234567")
    assert compose_default(org).splitlines()[0] == "Bank: KCB, Account name: Acme Ltd, Account no: 1234567"


def test_bank_with_only_a_name():
    assert compose_default(_org(payment_bank_name="KCB")).splitlines()[0] == "Bank: KCB"


def test_order_is_paybill_till_bank_extra_then_reference():
    org = _org(
        payment_paybill="123456", payment_till="98765", payment_bank_name="KCB",
        payment_extra_text="Call us first",
    )
    assert compose_default(org).splitlines() == [
        "M-Pesa Paybill: 123456",
        "M-Pesa Till: 98765",
        "Bank: KCB",
        "Call us first",
        "Use reference: {reference}",
    ]


def test_extra_text_with_reference_placeholder_suppresses_the_reference_line():
    org = _org(payment_till="98765", payment_extra_text="Quote {reference} when paying")
    assert compose_default(org).splitlines() == ["M-Pesa Till: 98765", "Quote {reference} when paying"]


def test_whitespace_only_fields_are_ignored():
    org = _org(payment_paybill="  ", payment_till="98765", payment_extra_text="  \n ")
    assert compose_default(org) == "M-Pesa Till: 98765\nUse reference: {reference}"


def test_nothing_set_returns_none_not_a_lone_reference_line():
    assert compose_default(_org()) is None
    assert compose_default(_org(payment_paybill="  ")) is None


def test_fill_replaces_both_placeholders_and_leaves_other_braces():
    out = fill("Pay {balance} ref {reference} {reference} {other}", "INV-1", "KSh 500.00")
    assert out == "Pay KSh 500.00 ref INV-1 INV-1 {other}"


def test_normalize_strips_and_blanks_become_none():
    assert normalize("  ") is None
    assert normalize(None) is None
    assert normalize(" a ") == "a"


# ── PDF rendering ────────────────────────────────────────────────────────────

import re  # noqa: E402

from app.services.pdf_service import render_html  # noqa: E402

_ITEMS = [{"description": "Consulting", "quantity": "10", "unit_price": "5000.00"}]


async def _doc_and_org(client, headers, client_id, **invoice_extra):
    created = await client.post(
        "/api/invoices", json={"client_id": client_id, "items": _ITEMS, **invoice_extra}, headers=headers
    )
    assert created.status_code == 201, created.text
    doc = (await client.get(f"/api/invoices/{created.json()['data']['id']}", headers=headers)).json()["data"]
    org = (await client.get("/api/organization", headers=headers)).json()["data"]
    return doc, org


def _instructions_block(html: str) -> str:
    m = re.search(r"Payment Instructions</div>(.*?)</div>", html, re.S)
    assert m, "no payment instructions block rendered"
    return m.group(1)


async def test_pdf_shows_stored_text_with_placeholders_filled(client, auth_headers, sample_client_id):
    doc, org = await _doc_and_org(
        client, auth_headers, sample_client_id, payment_instructions="Till 98765\nRef {reference}"
    )
    block = _instructions_block(render_html("invoice", doc, org))
    assert f"Till 98765\nRef {doc['id']}" in block
    assert "{reference}" not in block


async def test_pdf_escapes_html_in_stored_text(client, auth_headers, sample_client_id):
    doc, org = await _doc_and_org(
        client, auth_headers, sample_client_id, payment_instructions="<script>alert(1)</script> & co"
    )
    html = render_html("invoice", doc, org)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; co" in _instructions_block(html)


async def test_pdf_balance_placeholder_uses_the_current_balance(client, auth_headers, sample_client_id):
    doc, org = await _doc_and_org(
        client, auth_headers, sample_client_id, payment_instructions="Owing {balance}"
    )
    doc["payment_status"] = "partial"
    doc["amount_paid"] = str(float(doc["grand_total"]) - 1234.5)
    doc["balance_due"] = "1234.50"  # what InvoiceOut reports for that payment
    assert "Owing KSh 1,234.50" in _instructions_block(render_html("invoice", doc, org))


async def test_pdf_without_stored_text_keeps_the_builtin_wording(client, auth_headers, sample_client_id):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)
    assert doc["payment_instructions"] is None
    unpaid = _instructions_block(render_html("invoice", doc, org))
    assert "Pay via M-Pesa, Bank Transfer, or Cash. Use reference:" in unpaid
    assert doc["id"] in unpaid

    doc["payment_status"] = "partial"
    doc["amount_paid"] = "1000"
    partial = _instructions_block(render_html("invoice", doc, org))
    assert "remaining." in partial and "Pay via M-Pesa, Bank Transfer, or Cash. Reference:" in partial


async def test_pdf_paid_invoice_has_no_instructions_block(client, auth_headers, sample_client_id):
    doc, org = await _doc_and_org(
        client, auth_headers, sample_client_id, payment_instructions="Till 98765"
    )
    doc["payment_status"] = "paid"
    assert "Payment Instructions" not in render_html("invoice", doc, org)


async def test_pdf_balance_placeholder_matches_the_invoice_balance_with_withholding_tax(
    client, auth_headers, sample_client_id
):
    doc, org = await _doc_and_org(
        client, auth_headers, sample_client_id, wht_pct="2", payment_instructions="Owing {balance}"
    )
    # WHT is deducted by the client, so what is still owed is below the grand total.
    assert float(doc["balance_due"]) < float(doc["grand_total"])
    expected = f"Owing KSh {float(doc['balance_due']):,.2f}"
    assert expected in _instructions_block(render_html("invoice", doc, org))
