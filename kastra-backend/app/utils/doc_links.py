"""Secret codes for the public links we hand to clients.

The pay page and public quotation page are keyed by the document number, which
is sequential and so guessable. The PDFs show more (line items, client contact
details), so they additionally need a code that cannot be derived without the
server's secret key. The code is stateless: nothing is stored, and any place
that knows the document number can rebuild it.
"""
import base64
import hashlib
import hmac

from app.config import settings


def public_pdf_code(kind: str, doc_id: str) -> str:
    """`kind` is "invoice" or "quotation"; a code for one never opens the other."""
    digest = hmac.new(
        settings.secret_key.encode(), f"public-pdf:{kind}:{doc_id}".encode(), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(digest[:16]).decode().rstrip("=")


def is_valid_public_pdf_code(kind: str, doc_id: str, code: str | None) -> bool:
    if not isinstance(code, str) or not code:
        return False
    return hmac.compare_digest(code.encode(), public_pdf_code(kind, doc_id).encode())


def public_invoice_url(invoice_id: str) -> str:
    return f"{settings.primary_frontend_url}/pay/{invoice_id}?t={public_pdf_code('invoice', invoice_id)}"


def public_quotation_url(quotation_id: str) -> str:
    return f"{settings.primary_frontend_url}/portal/q/{quotation_id}?t={public_pdf_code('quotation', quotation_id)}"
