"""Payment instructions shown on unpaid invoices.

An organization sets structured details (Paybill, till, bank) plus free text; they are
composed into one default text. Each new invoice stores a snapshot of that text (or its own
override). `{reference}` and `{balance}` are filled in when a document is drawn, never when
the text is saved, so a partly paid invoice always shows its current balance.
"""

# Room for the largest default an organization can compose (six 100-character fields, 500 of extra
# text, labels and the reference line come to about 1,200): the create form sends that text back.
MAX_INVOICE_TEXT = 1500

_REFERENCE = "{reference}"


def normalize(text: str | None) -> str | None:
    """Strip the text; blank becomes None (meaning "use the built-in wording")."""
    if text is None:
        return None
    text = text.strip()
    return text or None


def _clean(value) -> str | None:
    return normalize(value) if isinstance(value, str) else None


def compose_default(org) -> str | None:
    """Build the organization's default text from its payment fields.

    Works on the ORM row and on OrganizationOut (attributes read with getattr).
    Returns None when no field is set.
    """
    def field(name: str) -> str | None:
        return _clean(getattr(org, name, None))

    lines: list[str] = []

    paybill = field("payment_paybill")
    if paybill:
        line = f"M-Pesa Paybill: {paybill}"
        account = field("payment_paybill_account")
        if account:
            line += f", Account: {account}"
        lines.append(line)

    till = field("payment_till")
    if till:
        lines.append(f"M-Pesa Till: {till}")

    bank_parts = [
        f"{label}: {v}"
        for label, v in (
            ("Bank", field("payment_bank_name")),
            ("Account name", field("payment_bank_account_name")),
            ("Account no", field("payment_bank_account_number")),
        )
        if v
    ]
    if bank_parts:
        lines.append(", ".join(bank_parts))

    extra = field("payment_extra_text")
    if extra:
        lines.append(extra)

    if not lines:
        return None
    if _REFERENCE not in "\n".join(lines):
        lines.append(f"Use reference: {_REFERENCE}")
    return "\n".join(lines)


def fill(text: str, reference: str, balance: str) -> str:
    """Fill the two placeholders. Plain replace, so any other braces stay as typed."""
    return text.replace(_REFERENCE, reference).replace("{balance}", balance)
