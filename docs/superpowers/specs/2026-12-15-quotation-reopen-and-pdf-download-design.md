# Reopen expired quotations + real PDF download (mobile-friendly)

Status: approved by Kelvin in conversation, 2026-12-15.

## Intent
1. A client who gives the job after a quotation expired must not be a dead end.
   Today the nightly job sets status `expired` (scheduler `_expire_quotations`),
   the client portal refuses accept/decline, and the owner UI offers no
   transition from `expired` (QuotationDetail `nextStatuses`, `canEdit`).
2. Quotations and invoices must be downloadable as a real PDF on a phone.
   Today the owner screens use `window.print()` (PDFPreviewModal), which on
   mobile asks for a printer. The server already renders both PDFs
   (`GET /api/quotations/{id}/pdf`, `GET /api/invoices/{id}/pdf`, WeasyPrint)
   but the frontend does not call them. The client-facing pages
   (`/portal/q/:id`, `/pay/:invoiceId`) have no PDF/print option.

## Goals
- Owner can reopen an `expired` (and `declined`) quotation to `pending` with a new expiry date, edit it, then accept/convert as normal.
- Owner and client can download quotation / invoice PDFs with one tap on mobile.

## Non-goals
- No change to the nightly expiry job or to the rule that the portal blocks
  responses on expired quotations (reopen is the owner's decision).
- No new statuses, no auto-honouring of old prices.
- Desktop print stays available.

## Approach (chosen; alternatives dropped)
Reopen via a dedicated owner action rather than letting the portal accept
expired quotations (that would silently honour stale prices) or letting the
status PATCH go anywhere (no transition rules today). PDF via the existing
server renderer fetched as a blob, rather than client-side html2pdf (heavier,
inconsistent with emailed PDFs).

## Design
**Reopen**
- Backend: `POST /api/quotations/{id}/reopen` (permission `can_edit_quotations`). Allowed from `expired` or `declined`; sets `pending`, clears `decline_reason`, sets `expires_at` = today + org `quotation_validity_days` (default 30), or an optional `expires_at` in the body. 400 for other statuses. Audit-log entry records user, old status and old expiry.
- Frontend: "Reopen" button on QuotationDetail for expired/declined, with a date field prefilled to the default expiry. After reopening, the quotation is `pending`, hence editable and re-sendable.

**PDF**
- Frontend: "Download PDF" button on QuotationDetail and InvoiceDetail calling the existing endpoints with `responseType: blob` (pattern already used for credit notes/payslips), saving as `{id}.pdf`. Keep "Print" in the preview modal.
- Public: `GET /api/portal/q/{quotation_id}/pdf` and an equivalent for the invoice at `/api/pay/{invoice_id}/pdf`, gated exactly like the existing public view of each (same identifier, no new exposure), with a Download PDF button on PublicQuotation and PublicPayment.

## Constraints
- Commit on `main`. Tests for reopen transitions (expired, declined, invalid status, org isolation) and the public PDF endpoints. Update Landing.jsx per the standing landing-page rule if the feature list there covers quotations.

## Left to the builder
Exact button placement, date-input component, filename format, and error toasts.
