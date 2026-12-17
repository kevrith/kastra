"""
Server-side PDF generation using Playwright + Jinja2.
Renders invoice/quotation data into a self-contained HTML document,
then prints it to PDF via headless Chromium.
"""
import asyncio
import io
import math
from pathlib import Path

import qrcode
import qrcode.image.svg
from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from app.utils.payment_instructions import fill as fill_payment_text, normalize as normalize_payment_text

_TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
_KRA_VERIFY_URL = "https://etims.kra.go.ke/etims-portal/searchDetails/"

_jinja_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATES_DIR)),
    autoescape=select_autoescape(["html"]),
)


def _ksh_filter(val) -> str:
    try:
        return f"KSh {float(val):,.2f}"
    except (TypeError, ValueError):
        return "KSh 0.00"


_CURRENCY_SYMBOLS = {
    "KES": "KSh", "USD": "$", "EUR": "€", "GBP": "£", "UGX": "USh",
    "TZS": "TSh", "ZAR": "R", "CNY": "¥", "INR": "₹", "AED": "AED",
}


def _money_filter(val, currency="KES") -> str:
    code = (currency or "KES").upper()
    symbol = _CURRENCY_SYMBOLS.get(code, code)
    try:
        return f"{symbol} {float(val):,.2f}"
    except (TypeError, ValueError):
        return f"{symbol} 0.00"


format_money = _money_filter  # the same "KSh 1,234.50" format the PDF uses, for other callers


def _fmtdate_filter(val) -> str:
    if val is None:
        return "—"
    try:
        from datetime import datetime
        if isinstance(val, str):
            val = datetime.fromisoformat(val)
        return val.strftime("%-d %b %Y")
    except Exception:
        return str(val)


_jinja_env.filters["ksh"] = _ksh_filter
_jinja_env.filters["money"] = _money_filter
_jinja_env.filters["fmtdate"] = _fmtdate_filter


def _org_initials(org_name: str) -> str:
    parts = (org_name or "B").split()
    return "".join(w[0] for w in parts if w)[:2].upper()


def _make_qr_svg(cu_invoice_no: str) -> str:
    url = f"{_KRA_VERIFY_URL}{cu_invoice_no}"
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(url, image_factory=factory, box_size=4, border=1)
    buf = io.BytesIO()
    img.save(buf)
    svg = buf.getvalue().decode("utf-8")
    # Strip XML declaration and set fixed size
    svg = svg.replace('<?xml version=\'1.0\' encoding=\'UTF-8\'?>\n', "")
    svg = svg.replace("<svg ", '<svg width="72" height="72" ')
    return svg


def _status_colors(doc_type: str, doc) -> dict:
    if doc_type == "invoice":
        status = doc.get("payment_status", "unpaid")
        return {
            "paid":    {"bg": "#dcfce7", "text": "#15803d"},
            "partial": {"bg": "#ffedd5", "text": "#c2410c"},
            "unpaid":  {"bg": "#fee2e2", "text": "#b91c1c"},
        }.get(status, {"bg": "#f3f4f6", "text": "#374151"})
    else:
        status = doc.get("status", "draft")
        return {
            "accepted": {"bg": "#dcfce7", "text": "#15803d"},
            "pending":  {"bg": "#ffedd5", "text": "#c2410c"},
            "declined": {"bg": "#fee2e2", "text": "#b91c1c"},
            "expired":  {"bg": "#fee2e2", "text": "#b91c1c"},
            "draft":    {"bg": "#f3f4f6", "text": "#374151"},
        }.get(status, {"bg": "#f3f4f6", "text": "#374151"})


def _build_context(doc_type: str, doc: dict, org: dict) -> dict:
    status_label = doc.get("payment_status") if doc_type == "invoice" else doc.get("status")
    status_color = _status_colors(doc_type, doc)

    grand_total = float(doc.get("grand_total", 0))
    amount_paid = float(doc.get("amount_paid", 0))
    balance_due = max(0.0, grand_total - amount_paid)
    paid_pct = math.floor((amount_paid / grand_total * 100)) if grand_total else 0

    qr_svg = None
    if doc_type == "invoice" and doc.get("etims_cu_invoice_no"):
        try:
            qr_svg = _make_qr_svg(doc["etims_cu_invoice_no"])
        except Exception:
            pass

    currency = (doc.get("currency") or "KES").upper()

    # Stored text with {reference}/{balance} filled in now, so a part-paid invoice shows its current
    # balance. None means the invoice has no text of its own and the template keeps the built-in wording.
    # {balance} is what the invoice itself says is still owed (after WHT, deposit and credits), the same
    # figure the on-screen document uses, so the PDF and the screen cannot disagree.
    owed = doc.get("balance_due")
    stored = normalize_payment_text(doc.get("payment_instructions"))
    payment_instructions_text = (
        fill_payment_text(stored, str(doc.get("id", "")), _money_filter(balance_due if owed is None else owed, currency))
        if stored else None
    )

    # What the client actually has to pay: the total less tax they withhold and any deposit already received.
    payable = (
        float(doc.get("grand_total") or 0)
        - float(doc.get("wht_amount") or 0)
        - (float(doc.get("deposit_amount") or 0) if doc_type == "invoice" else 0)
    )

    return {
        "payable": payable,
        "doc_type": doc_type,
        "doc": doc,
        "org": org,
        "org_initials": _org_initials(org.get("name", "")),
        "status_label": status_label,
        "status_color": status_color,
        "balance_due": balance_due,
        "payment_instructions_text": payment_instructions_text,
        "paid_pct": paid_pct,
        "qr_svg": qr_svg,
        "currency": currency,
        "is_foreign_currency": currency != "KES",
    }


DOCUMENT_TEMPLATES = ("classic", "executive", "vivid")


def render_html(doc_type: str, doc: dict, org: dict) -> str:
    """Render the document in the layout the business picked in Settings (the same three as on screen)."""
    ctx = _build_context(doc_type, doc, org)
    name = org.get("document_template")
    name = name if name in DOCUMENT_TEMPLATES else "classic"
    ctx["template_name"] = name
    return _jinja_env.get_template(f"document_{name}.html").render(**ctx)


async def html_to_pdf(html: str) -> bytes:
    return await asyncio.to_thread(
        lambda: HTML(string=html).write_pdf()
    )


async def generate_pdf(doc_type: str, doc: dict, org: dict) -> bytes:
    html = render_html(doc_type, doc, org)
    return await html_to_pdf(html)


_MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def render_payslip_html(payslip: dict, run: dict, org: dict) -> str:
    template = _jinja_env.get_template("payslip.html")
    return template.render(
        payslip=payslip,
        run=run,
        org=org,
        org_initials=_org_initials(org.get("name", "")),
        period_label=f"{_MONTH_NAMES[run['period_month']]} {run['period_year']}",
    )


async def generate_payslip_pdf(payslip: dict, run: dict, org: dict) -> bytes:
    html = render_payslip_html(payslip, run, org)
    return await html_to_pdf(html)


async def generate_credit_note_pdf(doc: dict, org: dict) -> bytes:
    template = _jinja_env.get_template("credit_note.html")
    html = template.render(
        doc=doc,
        org=org,
        org_initials=_org_initials(org.get("name", "")),
        currency=(doc.get("currency") or "KES").upper(),
    )
    return await html_to_pdf(html)


async def generate_delivery_note_pdf(doc: dict, org: dict) -> bytes:
    template = _jinja_env.get_template("delivery_note.html")
    html = template.render(
        doc=doc,
        org=org,
        org_initials=_org_initials(org.get("name", "")),
    )
    return await html_to_pdf(html)


async def generate_statement_pdf(ctx: dict, org: dict) -> bytes:
    template = _jinja_env.get_template("statement.html")
    html = template.render(
        org=org,
        org_initials=_org_initials(org.get("name", "")),
        **ctx,
    )
    return await html_to_pdf(html)
