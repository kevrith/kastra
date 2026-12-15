# Reopen Expired Quotations + Real PDF Download Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the owner reopen an expired/declined quotation when a client gives the job late, and let owners and clients download quotations/invoices as real PDFs on a phone.

**Architecture:** One new owner endpoint (`POST /api/quotations/{id}/reopen`) moves a quotation back to `pending` with a fresh expiry. The existing WeasyPrint renderer (`generate_pdf`) is exposed through two new public endpoints and wired into new "Download PDF" buttons via blob download, replacing reliance on `window.print()` on mobile.

**Tech Stack:** FastAPI + SQLAlchemy async + pytest-asyncio (backend, `kastra-backend/`); React + Vite + vitest/jsdom (frontend, `kastra-frontend/`).

**Spec:** `docs/superpowers/specs/2026-12-15-quotation-reopen-and-pdf-download-design.md`

## Global Constraints

- Commit directly on `main`. Do not create branches or worktrees. Never add a `Co-Authored-By` line to commit messages. Never commit `.env` or secrets.
- Reopen: permission `can_edit_quotations`; allowed from `expired` or `declined`; result status `pending`; clears `decline_reason`; new `expires_at` = now + `organization.quotation_validity_days` days (org default 30) unless the body supplies `expires_at`; any other status returns 400; audit-logged with user, old status, old expiry.
- The nightly expiry job and the portal's "expired quotations can't be accepted" rule do not change.
- Public PDF endpoints are gated exactly like the existing public views (`GET /api/portal/q/{id}`, `GET /api/pay/{id}`): knowing the id is the only gate, no status check.
- Desktop print (`PDFPreviewModal` "Print / Save PDF") stays.
- Icons: lucide-react only (`FileDown` for download).
- Calls made by the plan author, not in the spec (flag to Kelvin on handoff):
  1. Reopen is also allowed for a `pending` quotation whose `expires_at` has passed but which the nightly job hasn't yet flipped to `expired` (otherwise there is a dead window until the job runs).
  2. The old "Move to: pending" button for declined quotations is removed in favour of Reopen, because it never reset the expiry date and the nightly job would immediately re-expire the quotation.
  3. The public quotation page currently shows an expired quotation as "Draft" with no explanation; it gets an "Expired" label and message.

## Review Focus

- Reopening an `accepted` or already-converted quotation must 400 and leave it untouched (Task 1).
- Reopening another organization's quotation must 404 (Task 1).
- A supplied `expires_at` in the past must 400, so the nightly job can't instantly re-expire it (Task 1).
- A reopened quotation must not report `is_expired` and must be editable/convertible after acceptance (Task 1).
- Public PDF for an unknown id must 404, not 500 (Task 2).
- A failed PDF download on the phone must show an error, not silently do nothing (Task 3).

---

### Task 1: Reopen endpoint

**Files:**
- Modify: `kastra-backend/app/schemas/quotation.py` (add `QuotationReopen`)
- Modify: `kastra-backend/app/routers/quotations.py` (add route after `update_status`)
- Test: `kastra-backend/tests/test_quotations.py`

**Interfaces:**
- Produces: `POST /api/quotations/{quotation_id}/reopen`, body `{"expires_at": <ISO datetime> | null}` (body optional), returns `Response[QuotationOut]` (same shape as `update_status`). Frontend Task 4 relies on this.
- Produces: schema `QuotationReopen(BaseModel)` with `expires_at: datetime | None = None`.

- [ ] **Step 1: Write failing tests** in `tests/test_quotations.py`, using `_create_quotation`/`_accept_quotation` plus a local helper `_expired_quotation(client, auth_headers, client_id)` that creates a `pending` quotation with `expires_at` in the past via `POST /api/quotations` and then `PATCH .../status` to `"expired"`. Tests (names and assertions):
  - `test_reopen_expired_sets_pending_with_future_expiry`: 200; `status == "pending"`; `is_expired is False`; `expires_at` parses to a datetime within 29–31 days of now (org default 30).
  - `test_reopen_declined_clears_reason`: decline via status PATCH with `decline_reason` set through the portal-free path (set via `PATCH status declined`; assert `decline_reason is None` after reopen).
  - `test_reopen_with_explicit_expiry`: body `expires_at` = now + 5 days → response `expires_at` date equals it.
  - `test_reopen_past_expiry_rejected`: body `expires_at` yesterday → 400, quotation still `expired`.
  - `test_reopen_accepted_rejected`: accepted quotation → 400, status stays `accepted`.
  - `test_reopen_pending_not_yet_expired_rejected`: fresh pending quotation with future expiry → 400.
  - `test_reopen_pending_past_expiry_allowed`: pending with past `expires_at` (job hasn't run) → 200, `is_expired is False`.
  - `test_reopen_other_org_404`: `other_org_headers` → 404.
  - `test_reopened_quotation_can_be_accepted_and_converted`: reopen, `_accept_quotation`, `POST .../convert` → 200.
  - `test_reopen_is_audited`: after reopen, `GET /api/audit-logs` (check the route name in `tests/test_audit_logs.py`) contains an entry with `resource_id == quotation id` whose detail mentions "reopened".

- [ ] **Step 2: Run to verify they fail**

Run: `cd kastra-backend && pytest tests/test_quotations.py -k reopen -v`
Expected: FAIL (404/405, route missing).

- [ ] **Step 3: Implement** `class QuotationReopen(BaseModel)` in `app/schemas/quotation.py`, and `async def reopen_quotation(quotation_id: str, request: Request, payload: QuotationReopen | None = None, db=Depends(get_db), current_user=Depends(require_permission("can_edit_quotations")))` in `app/routers/quotations.py`, decorated `@router.post("/{quotation_id}/reopen", response_model=Response[QuotationOut])`. Load the quotation exactly as `update_status` does (org-scoped, `_load_full`, 404 if missing); eligible = status in (`expired`, `declined`) or (status `pending` and `expires_at` not None and before now), else 400 with a message naming the current status; load the org for `quotation_validity_days`; reject a supplied `expires_at` that is not in the future with 400; set status/expiry, clear `decline_reason`; `flush`, `refresh`, then `log_for_user(..., action="update", resource_type="quotation", resource_id=qt.id, detail=f"Quotation {qt.id} reopened (was {old_status}, expiry {old_expiry:%Y-%m-%d} → {new:%Y-%m-%d}).")` and return `Response(data=qt)`.

- [ ] **Step 4: Run to verify they pass**

Run: `cd kastra-backend && pytest tests/test_quotations.py -v`
Expected: all PASS, including the pre-existing tests.

- [ ] **Step 5: Commit**

```bash
git add kastra-backend/app/schemas/quotation.py kastra-backend/app/routers/quotations.py kastra-backend/tests/test_quotations.py
git commit -m "feat(quotations): reopen expired or declined quotations with a fresh expiry"
```

---

### Task 2: Public PDF endpoints (and owner PDF coverage)

**Files:**
- Modify: `kastra-backend/app/routers/portal.py` (add `GET /q/{quotation_id}/pdf`)
- Modify: `kastra-backend/app/routers/pay.py` (add `GET /{invoice_id}/pdf`)
- Test: `kastra-backend/tests/test_quotations.py`, `kastra-backend/tests/test_invoices.py`

**Interfaces:**
- Produces: `GET /api/portal/q/{quotation_id}/pdf` and `GET /api/pay/{invoice_id}/pdf`, no auth, response `application/pdf` with `Content-Disposition: attachment; filename="{id}.pdf"`; 404 `{"detail": "... not found"}` for unknown ids. Frontend Task 5 relies on these.
- Consumes: `generate_pdf(doc_type: str, doc: dict, org: dict) -> bytes` from `app.services.pdf_service`; `QuotationOut` / `InvoiceOut` + `OrganizationOut` `.model_dump(mode="json")` exactly as the authenticated routes build `doc` and `org_data` (`quotations.py:490`, `invoices.py:458`).

- [ ] **Step 1: Write failing tests** (the owner routes have no tests today, so cover them too; model the PDF assertions on `tests/test_reports.py:223`, create the invoice as `tests/test_invoices.py` does):
  - `test_owner_quotation_pdf_downloads`: 200, `content-type == "application/pdf"`, body starts with `b"%PDF"`.
  - `test_public_quotation_pdf_needs_no_auth`: same assertions with no headers.
  - `test_public_quotation_pdf_unknown_id_404`.
  - `test_owner_invoice_pdf_downloads` and `test_public_invoice_pdf_needs_no_auth` (put in `test_invoices.py`), `test_public_invoice_pdf_unknown_id_404`.

- [ ] **Step 2: Run to verify the public ones fail**

Run: `cd kastra-backend && pytest tests/test_quotations.py tests/test_invoices.py -k pdf -v`
Expected: public tests FAIL (404 from missing route); owner tests PASS.

- [ ] **Step 3: Implement** the two routes. Reuse each router's existing eager-load options (`selectinload` for client, items, charges, organization; mirror `_load_full` from the owner routers for the full `QuotationOut`/`InvoiceOut` shape — import it from the owner router module or move it to a shared place, do not copy it); take the organization from `qt.organization` / `inv.organization`; return `fastapi.responses.Response` with the headers above.

- [ ] **Step 4: Run to verify they pass**

Run: `cd kastra-backend && pytest tests/test_quotations.py tests/test_invoices.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add kastra-backend/app/routers/portal.py kastra-backend/app/routers/pay.py kastra-backend/tests/test_quotations.py kastra-backend/tests/test_invoices.py
git commit -m "feat(pdf): public quotation and invoice PDF downloads"
```

---

### Task 3: Frontend download plumbing + owner "Download PDF" buttons

**Files:**
- Create: `kastra-frontend/src/utils/downloadBlob.js`, `kastra-frontend/src/utils/downloadBlob.test.js`
- Modify: `kastra-frontend/src/api/quotations.js`, `kastra-frontend/src/api/invoices.js`
- Modify: `kastra-frontend/src/pages/invoices/InvoiceNotesSections.jsx` (replace its local `downloadBlob` with the import)
- Modify: `kastra-frontend/src/pages/quotations/QuotationDetail.jsx`, `kastra-frontend/src/pages/invoices/InvoiceDetail.jsx`

**Interfaces:**
- Produces: `export function downloadBlob(blob: Blob, filename: string): void` in `src/utils/downloadBlob.js`. Task 5 uses it.
- Produces: `downloadQuotationPdf(id)` and `downloadInvoicePdf(id)`: `api.get(\`/api/quotations/${id}/pdf\`, { responseType: "blob" })`, same for invoices (same pattern as `downloadCreditNotePdf`).

- [ ] **Step 1: Write failing test** `downloadBlob.test.js`: stub `URL.createObjectURL`/`revokeObjectURL` with `vi.fn()` and spy on `HTMLAnchorElement.prototype.click`; call `downloadBlob(new Blob(["x"]), "QT-1.pdf")`; assert `createObjectURL` called with the blob, the click happened once, the anchor's `download` was `"QT-1.pdf"`, and `revokeObjectURL` was called.

- [ ] **Step 2: Run to verify it fails**

Run: `cd kastra-frontend && npx vitest run src/utils/downloadBlob.test.js`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement** `downloadBlob` by moving the existing function body from `InvoiceNotesSections.jsx` into the new util (append the anchor to `document.body` before clicking and remove it after, so iOS Safari honours it); add the two API functions; in both detail pages add a `Download PDF` button (`btn-secondary`, `FileDown` icon, next to the existing "PDF" preview button) whose handler awaits the API call, calls `downloadBlob(data, \`${id}.pdf\`)`, shows a "Generating…" disabled state while busy, and on failure shows an inline error string "Could not download the PDF. Please try again." (no silent failure).

- [ ] **Step 4: Run tests and lint**

Run: `cd kastra-frontend && npx vitest run && npm run lint`
Expected: all PASS, no new lint errors.

- [ ] **Step 5: Commit**

```bash
git add kastra-frontend/src
git commit -m "feat(pdf): one-tap PDF download on quotation and invoice screens"
```

---

### Task 4: Reopen UI on the quotation screen

**Files:**
- Create: `kastra-frontend/src/utils/quotations.js`, `kastra-frontend/src/utils/quotations.test.js`
- Modify: `kastra-frontend/src/api/quotations.js`, `kastra-frontend/src/pages/quotations/QuotationDetail.jsx`

**Interfaces:**
- Consumes: Task 1 endpoint.
- Produces: `reopenQuotation(id, expires_at = null)` → `api.post(\`/api/quotations/${id}/reopen\`, expires_at ? { expires_at } : {})`.
- Produces: `export function canReopenQuotation(q: { status: string, is_expired?: boolean }): boolean` in `src/utils/quotations.js`: true for `expired`, `declined`, or `pending` with `is_expired`; false otherwise (incl. `draft`, `accepted`).

- [ ] **Step 1: Write failing tests** `quotations.test.js`: `canReopenQuotation` true for expired, declined, pending+is_expired; false for draft, accepted, pending without `is_expired`, and an accepted quotation flagged converted.

- [ ] **Step 2: Run to verify it fails**

Run: `cd kastra-frontend && npx vitest run src/utils/quotations.test.js`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement** the helper and API function. In `QuotationDetail.jsx`: when `canReopenQuotation(quotation)`, show a "Reopen" `btn-primary` that opens a small modal (reuse the existing `Modal` already imported) with a date input defaulting to today + the org's `quotation_validity_days` (the page already fetches `org`; fall back to 30) and a confirm button; confirm calls `reopenQuotation(id, <ISO of chosen date>)`, then `load()`; show the server's `detail` on error. Remove `declined: ["pending"]` from `nextStatuses` so Reopen is the only way back from declined. The page's 15-second polling and `canEdit` already treat `pending` correctly.

- [ ] **Step 4: Run tests and lint**

Run: `cd kastra-frontend && npx vitest run && npm run lint`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add kastra-frontend/src
git commit -m "feat(quotations): Reopen button for expired and declined quotations"
```

---

### Task 5: Client-facing pages: Download PDF + correct expired display

**Files:**
- Modify: `kastra-frontend/src/api/portal.js`, `kastra-frontend/src/api/pay.js`
- Modify: `kastra-frontend/src/pages/portal/PublicQuotation.jsx`, `kastra-frontend/src/pages/pay/PublicPayment.jsx`

**Interfaces:**
- Consumes: Task 2 endpoints; `downloadBlob` from Task 3.
- Produces: `getPublicQuotationPdf(id)` in `api/portal.js` and `getPublicInvoicePdf(id)` in `api/pay.js`, both `portalApi`/`payApi` `.get(<path>/pdf, { responseType: "blob" })` (these files use their own unauthenticated axios instances; do not use `api/axios.js`).

- [ ] **Step 1: Implement** the two API functions; add a "Download PDF" button (`FileDown` icon, "Generating…" busy state, inline error on failure as in Task 3) in the header card of `PublicQuotation.jsx` and in the invoice summary of `PublicPayment.jsx`, visible regardless of status.

- [ ] **Step 2: Fix the expired display** in `PublicQuotation.jsx`: add `expired: { label: "Expired", cls: "bg-orange-100 text-orange-700" }` to `STATUS_LABELS` (today an `expired` status falls back to the "Draft" label because the backend's `is_expired` is only true for draft/pending), avoid showing a second "Expired" pill when status is already `expired`, and show the line "This quotation has expired. Please contact {business_name} to have it reopened." (with their phone/email links already on the page) when status is `expired` or `is_expired`.

- [ ] **Step 3: Verify in the browser** (launch with the `run` skill or `npm run dev` plus the backend): open `/portal/q/<id>` for a pending, an expired and an accepted quotation, and `/pay/<invoice id>`; click Download PDF in each at a ≈390px-wide viewport; confirm the PDF saves and the expired page shows the label and message. Report what was actually observed.

- [ ] **Step 4: Run tests and lint**

Run: `cd kastra-frontend && npx vitest run && npm run lint`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add kastra-frontend/src
git commit -m "feat(portal): clients can download quotation and invoice PDFs; show expired quotations as expired"
```

---

### Task 6: Landing page, docs and full verification

**Files:**
- Modify: `kastra-frontend/src/pages/Landing.jsx` (the "Quotations & Proposals" `desc`, line ≈19, in the existing tone: mention reopening expired quotations and one-tap PDF download on any device)
- Modify (if they describe quotation statuses or PDF/print): `kastra-frontend/src/pages/Help.jsx`, `kastra-frontend/src/pages/Docs.jsx`

- [ ] **Step 1: Update** the landing copy and any Help/Docs text that says to "print to save as PDF" or lists quotation statuses without Reopen.

- [ ] **Step 2: Full verification**

Run: `cd kastra-backend && pytest -q` then `cd ../kastra-frontend && npx vitest run && npm run lint && npm run build`
Expected: all green. Report real output; if anything fails, say so and fix before committing.

- [ ] **Step 3: Secret scan** of the diff since the design-doc commit: `git diff 8596845 --stat` and `git diff 8596845 | grep -niE "password|secret|api[_-]?key|token"` — confirm any hits are identifiers, not values.

- [ ] **Step 4: Commit**

```bash
git add kastra-frontend/src
git commit -m "docs: landing and help copy for quotation reopen and PDF download"
```
