# Secret Code on Public PDF Links Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Public invoice and quotation PDFs can only be downloaded with an unguessable code carried in the client's link.

**Architecture:** A stateless HMAC code derived from the server secret and the document id (`app/utils/doc_links.py`). PDF routes require it as query param `t`; every place that builds a client link appends it; owner/portal API responses expose it as `public_token` so the frontend can build links; the public pages show Download PDF only when `t` is in the URL.

**Tech Stack:** FastAPI + pytest-asyncio (backend), React + vitest (frontend).

**Spec:** `docs/superpowers/specs/2026-12-15-public-pdf-link-security-design.md`

## Global Constraints

- Commit directly on `main`; no branches/worktrees; no `Co-Authored-By` line; never commit `.env` or secrets.
- Code = `base64url(HMAC-SHA256(settings.secret_key, f"public-pdf:{kind}:{doc_id}")[:16])` without padding (22 chars); `kind` is `"invoice"` or `"quotation"`; compare with `hmac.compare_digest`.
- A missing or wrong `t` returns the same 404 and the same detail message as an unknown document ("Invoice not found" / "Quotation not found"). The 20/minute;200/hour rate limit stays.
- Links already sent (no `t`) must keep working for view / pay / accept / decline; they only lose the Download PDF button.
- The pay page and public quotation page themselves stay open by number (spec non-goal).
- Run backend tests with the scratchpad venv: `PATH=/tmp/claude-1000/s/113147042410/scratchpad/venv/bin:$PATH ./scripts/run-tests.sh <args>` from `kastra-backend/`.

## Review Focus

- A code issued for an invoice must not open a quotation PDF with the same id, nor another invoice's PDF (Task 1, 2).
- An empty or very long `t` must 404, not 500 (Task 2).
- The owner's WhatsApp reminder and every email link carries the code, so a client reaching the PDF from an old-style path is impossible by accident (Task 3).
- A link copied while paying a partial amount keeps both `amount` and `t` (Task 5).
- A client portal "back" link keeps working when `t` is added (Task 5).

---

### Task 1: Code helper

**Files:**
- Create: `kastra-backend/app/utils/doc_links.py`
- Test: `kastra-backend/tests/test_doc_links.py`

**Interfaces:**
- Produces: `public_pdf_code(kind: str, doc_id: str) -> str`; `is_valid_public_pdf_code(kind: str, doc_id: str, code: str | None) -> bool`; `public_invoice_url(invoice_id: str) -> str` (`{settings.primary_frontend_url}/pay/{id}?t={code}`); `public_quotation_url(quotation_id: str) -> str` (`.../portal/q/{id}?t={code}`).

- [ ] **Step 1: Write failing tests** in `tests/test_doc_links.py` (sync tests): `test_code_is_22_url_safe_chars` (matches `^[A-Za-z0-9_-]{22}$`); `test_code_is_stable_per_document`; `test_code_differs_between_documents_and_kinds` (invoice `X-1` vs `X-2`, and `invoice` vs `quotation` for the same id); `test_valid_code_accepted`; `test_wrong_empty_none_and_overlong_codes_rejected` (`"wrong"`, `""`, `None`, `"A"*10_000` all False; a code for another document False); `test_urls_embed_the_code` (both URL helpers end with `?t=<public_pdf_code(...)>` and start with `settings.primary_frontend_url`).

- [ ] **Step 2: Run to verify they fail**

Run: `./scripts/run-tests.sh tests/test_doc_links.py -q` → Expected: FAIL (module not found).

- [ ] **Step 3: Implement** the four functions in `app/utils/doc_links.py` per the Global Constraints; `is_valid_public_pdf_code` returns False for non-str/empty input before comparing.

- [ ] **Step 4: Run to verify they pass** — Expected: PASS.

- [ ] **Step 5: Commit** `feat(security): signed codes for public document links`.

---

### Task 2: PDF routes require the code

**Files:**
- Modify: `kastra-backend/app/routers/portal.py` (`download_public_quotation_pdf`), `kastra-backend/app/routers/pay.py` (`download_public_invoice_pdf`)
- Test: `kastra-backend/tests/test_quotations.py`, `kastra-backend/tests/test_invoices.py`

**Interfaces:**
- Consumes: `public_pdf_code`, `is_valid_public_pdf_code` from Task 1.
- Produces: both routes take optional query param `t: str | None = None`.

- [ ] **Step 1: Update and add tests.** The existing `test_public_quotation_pdf_needs_no_auth` / `test_public_invoice_pdf_needs_no_auth` now pass `?t=<public_pdf_code(kind, id)>`. Add per route: `test_public_*_pdf_without_code_is_404` (detail equals "Quotation not found" / "Invoice not found"); `test_public_*_pdf_with_wrong_code_is_404`; `test_public_*_pdf_with_overlong_code_is_404` (`"A"*5000`); `test_public_*_pdf_rejects_other_documents_code` (for quotations: a code for an invoice with the same id string; for invoices: a code for a second invoice). The two rate-limit tests keep working unchanged.

- [ ] **Step 2: Run to verify they fail** — `./scripts/run-tests.sh tests/test_quotations.py tests/test_invoices.py -k pdf -q` → Expected: new "without/wrong code" tests FAIL (200 returned).

- [ ] **Step 3: Implement** — after loading the document and before rendering, raise the same 404 as the not-found branch when `not is_valid_public_pdf_code(kind, id, t)`. Check the code before touching the database so a bad code costs no query.

- [ ] **Step 4: Run to verify they pass** — same command → Expected: PASS.

- [ ] **Step 5: Commit** `fix(security): public PDFs need the secret code from the link`.

---

### Task 3: Every client link carries the code

**Files:**
- Modify: `kastra-backend/app/services/email_service.py` (the invoice-email, quotation-email, due-soon and overdue pay/portal links at ≈208, 236, 381, 678), `kastra-backend/app/routers/invoices.py` (WhatsApp `pay_link` ≈446)
- Test: `kastra-backend/tests/test_invoices.py`, `kastra-backend/tests/test_quotations.py`

**Interfaces:**
- Consumes: `public_invoice_url`, `public_quotation_url` (Task 1).

- [ ] **Step 1: Write failing tests.** Invoice WhatsApp reminder (`POST /api/invoices/{id}/remind` returns the wa.me URL in `message`; read the route to confirm the method/path in `tests/test_invoices.py` or the router): the returned text contains `public_invoice_url(inv_id)` (URL-decoded). For emails: render-level tests that patch the module's send function (find how existing email tests capture HTML, e.g. grep `send_invoice_email` / `_send` in tests; if none, monkeypatch the low-level sender in `email_service` to capture the html argument) and assert `public_invoice_url(id)` is in the invoice, due-soon and overdue email HTML and `public_quotation_url(id)` in the quotation email HTML.

- [ ] **Step 2: Run to verify they fail** → Expected: FAIL (links have no `?t=`).

- [ ] **Step 3: Implement** — replace each inline `f"{settings.primary_frontend_url}/pay/{invoice_id}"` / `/portal/q/{quotation_id}` with the Task 1 helpers.

- [ ] **Step 4: Run to verify they pass**, then `grep -rn "/pay/\|portal/q/" kastra-backend/app` shows no remaining hand-built client links. Expected: PASS and no stragglers.

- [ ] **Step 5: Commit** `fix(security): client links in emails and WhatsApp carry the secret code`.

---

### Task 4: Expose `public_token` on API responses

**Files:**
- Modify: `kastra-backend/app/schemas/invoice.py` (`InvoiceOut`), `kastra-backend/app/schemas/quotation.py` (`QuotationOut`), `kastra-backend/app/routers/portal.py` (`PortalInvoiceOut`, `PortalQuotationOut`)
- Test: `kastra-backend/tests/test_invoices.py`, `kastra-backend/tests/test_quotations.py`

**Interfaces:**
- Consumes: `public_pdf_code` (Task 1).
- Produces: field `public_token: str` (a `@computed_field` property) on those four models; frontend Tasks 5 relies on it.

- [ ] **Step 1: Write failing tests.** `GET /api/quotations/{id}` and `GET /api/invoices/{id}` (owner) return `data["public_token"] == public_pdf_code(kind, id)`. For the client portal list: find the existing portal test or create the data (client has `portal_token`; `GET /api/portal/c/{portal_token}`; fetch the client's token through `GET /api/clients/{id}`) and assert each invoice and quotation entry has the matching `public_token`.

- [ ] **Step 2: Run to verify they fail** → Expected: FAIL (KeyError).

- [ ] **Step 3: Implement** the four computed fields; follow the existing `@computed_field @property` style used for `is_expired`.

- [ ] **Step 4: Run the full backend suite** (`./scripts/run-tests.sh -q -p no:cacheprovider`, ≈4 min). Expected: all PASS.

- [ ] **Step 5: Commit** `feat(security): expose public_token to the owner app and client portal`.

---

### Task 5: Frontend uses the code

**Files:**
- Modify: `kastra-frontend/src/api/pay.js`, `kastra-frontend/src/api/portal.js`, `kastra-frontend/src/pages/pay/PublicPayment.jsx`, `kastra-frontend/src/pages/portal/PublicQuotation.jsx`, `kastra-frontend/src/pages/invoices/InvoiceDetail.jsx` (≈422), `kastra-frontend/src/pages/quotations/QuotationDetail.jsx` (≈157, 173), `kastra-frontend/src/pages/portal/ClientPortal.jsx` (≈206, 238)
- Test: `kastra-frontend/src/pages/portal/PublicQuotation.test.jsx`, new `kastra-frontend/src/pages/pay/PublicPayment.test.jsx` (only if feasible with the existing mocks, otherwise extend a pure helper test), `kastra-frontend/src/utils/publicLinks.test.js`

**Interfaces:**
- Produces: `publicInvoicePdfUrl(id, code)` and `publicQuotationPdfUrl(id, code)` (append `?t=<encodeURIComponent(code)>`); `export function withCode(path: string, code: string | undefined): string` in `src/utils/publicLinks.js` which appends `t=` using `?` or `&` as appropriate and returns `path` unchanged when `code` is falsy.

- [ ] **Step 1: Write failing tests.** `publicLinks.test.js`: `withCode("/pay/X", "abc")` → `/pay/X?t=abc`; `withCode("/pay/X?amount=5.00", "abc")` → `/pay/X?amount=5.00&t=abc`; `withCode("/p", undefined)` → `/p`; the code is URL-encoded. `PublicQuotation.test.jsx`: with `?t=abc` in the route the Download PDF link has `href` ending `/pdf?t=abc`; without `t` there is no Download PDF link (and the rest of the page still renders). Same two cases for the pay page if testable.

- [ ] **Step 2: Run to verify they fail** → Expected: FAIL.

- [ ] **Step 3: Implement.** Pages read `t` with `useSearchParams` and render the PDF link only when present; owner link builders use `withCode(link, invoice.public_token)` / `quotation.public_token` (keep `?amount=` working via the `&` rule); `ClientPortal` links append the code alongside the existing `back` param using `inv.public_token` / `qt.public_token`.

- [ ] **Step 4: Run** `npx vitest run && npm run lint && npm run build` in `kastra-frontend/` → Expected: all PASS, 0 lint errors, build OK.

- [ ] **Step 5: Browser check** (throwaway backend on the `kastra_test` DB as before, `e2e` scripts in the scratchpad): the pay link built by the owner includes `?t=`, Download PDF works from it, the same page without `t` shows no PDF button, and a manual request to the PDF URL without `t` returns 404. Stop every process you start.

- [ ] **Step 6: Commit** `feat(security): client pages use the secret code for PDF downloads`.

---

### Task 6: Final verification

- [ ] **Step 1:** Full backend suite and frontend `npx vitest run && npm run lint && npm run build`; secret scan of the diff since `b36d61f` (`git diff b36d61f | grep -niE "password|secret|api[_-]?key|token"` — hits must be identifiers, not values; `secret_key` read from `settings` is fine).
- [ ] **Step 2:** Update the Help/Docs quotation-and-PDF guide line "Clients get the same button on their quotation and payment links" to say it appears on the link you send them (links sent before this change have no PDF button).
- [ ] **Step 3: Commit** `docs: note that older client links have no PDF button`.
