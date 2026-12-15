# Secret code on public invoice/quotation PDF links

Status: approved by Kelvin in conversation, 2026-12-15.

## Intent
The public PDF routes (`GET /api/pay/{invoice_id}/pdf`, `GET /api/portal/q/{quotation_id}/pdf`)
are gated only by the document number, which is sequential and guessable. The PDFs show
line items and the client's phone/email/address, which the public pages do not
(the invoice pay page shows only names and totals). Anyone could enumerate them.

## Goals
- A PDF can only be downloaded with a secret code that cannot be guessed or derived without the server key.
- Existing links already sent to clients keep working for what they do today (view, pay, accept/decline); they just do not offer the PDF.

## Non-goals
- The pay page and the public quotation page themselves stay open by number (closing them would break every link already sent). Tracked as a separate decision.
- No database change, no stored tokens, no per-document revocation.

## Design (approach chosen: stateless signed code)
- `code = base64url(first 16 bytes of HMAC-SHA256(settings.secret_key, "public-pdf:<kind>:<doc id>"))`, 22 chars, `kind` is `invoice` or `quotation`. Compared with `hmac.compare_digest`. A code for one document or kind is useless for another.
- The PDF routes take query param `t`; missing or wrong -> the same 404 as an unknown document (no confirmation that the document exists). Rate limit stays.
- Every place that builds a client link appends `?t=<code>`: invoice/due-soon/overdue/quotation emails, the WhatsApp reminder, the owner's copy-link/WhatsApp buttons, and the client portal lists. Owner and portal API responses expose a computed `public_token` so the frontend can build links.
- `PublicPayment` and `PublicQuotation` read `t` from the URL and show Download PDF only when it is present, linking to the PDF with `t`.
- Applied to quotations as well as invoices (same hole class, near-zero extra cost).

## Alternatives dropped
Stored per-document token (needs migration + backfill, same effect); short-lived signed URL issued by the page (useless: the page itself is open by number, so anyone could fetch the URL); gating via the client-portal token only (clients arrive from emails that carry no portal token).

## Left to the builder
Exact module name for the helper, and wording of any test names.
