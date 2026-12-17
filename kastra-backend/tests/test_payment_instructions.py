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
