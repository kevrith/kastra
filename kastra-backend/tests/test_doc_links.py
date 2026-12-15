import re

from app.config import settings
from app.utils.doc_links import (
    is_valid_public_pdf_code,
    public_invoice_url,
    public_pdf_code,
    public_quotation_url,
)


def test_code_is_22_url_safe_chars():
    assert re.fullmatch(r"[A-Za-z0-9_-]{22}", public_pdf_code("invoice", "AW-INV-2026-001"))


def test_code_is_stable_per_document():
    assert public_pdf_code("invoice", "AW-INV-2026-001") == public_pdf_code("invoice", "AW-INV-2026-001")


def test_code_differs_between_documents_and_kinds():
    a = public_pdf_code("invoice", "AW-INV-2026-001")
    assert a != public_pdf_code("invoice", "AW-INV-2026-002")
    assert a != public_pdf_code("quotation", "AW-INV-2026-001")


def test_valid_code_accepted():
    code = public_pdf_code("quotation", "AW-QT-2026-001")
    assert is_valid_public_pdf_code("quotation", "AW-QT-2026-001", code) is True


def test_wrong_empty_none_and_overlong_codes_rejected():
    other = public_pdf_code("invoice", "AW-INV-2026-002")
    for bad in ("wrong", "", None, "A" * 10_000, other):
        assert is_valid_public_pdf_code("invoice", "AW-INV-2026-001", bad) is False


def test_a_code_for_one_kind_does_not_open_the_other():
    code = public_pdf_code("invoice", "X-1")
    assert is_valid_public_pdf_code("quotation", "X-1", code) is False


def test_urls_embed_the_code():
    inv = public_invoice_url("AW-INV-2026-001")
    assert inv == f"{settings.primary_frontend_url}/pay/AW-INV-2026-001?t={public_pdf_code('invoice', 'AW-INV-2026-001')}"
    qt = public_quotation_url("AW-QT-2026-001")
    assert qt == f"{settings.primary_frontend_url}/portal/q/AW-QT-2026-001?t={public_pdf_code('quotation', 'AW-QT-2026-001')}"
