# Pay Page Hardening (A + B) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native). Steps use checkbox syntax.

**Goal:** Stop strangers abusing the public pay endpoints, hide client email from anonymous visitors, and make sure a second M-Pesa prompt can never orphan the first payment.

**Spec:** `docs/superpowers/specs/2026-12-17-pay-page-hardening-design.md`

## Global Constraints
- Commit on `main`; no branches; no `Co-Authored-By`; no secrets. Backend tests: `PATH=/tmp/claude-1000/s/113147042410/scratchpad/venv/bin:$PATH ./scripts/run-tests.sh <args>` from `kastra-backend/`.
- Limits: GET `60/minute`; mpesa `5/minute;20/hour`; paystack initialize `10/minute;30/hour`.
- Existing links keep working: no code means no email and no PDF, nothing else changes.

## Review Focus
- Two STK pushes then a successful callback for the FIRST checkout id still marks the invoice paid (Task 1).
- Callback for an id from before this deploy (legacy column only) still works (Task 1).
- A callback id that matches nothing still returns the accepted response (Task 1).
- The polling GET with a wrong code returns the invoice without the email, never an error (Task 2).

### Task 1: Track every M-Pesa request
**Files:** Create `kastra-backend/app/models/mpesa_request.py`, `kastra-backend/alembic/versions/mpr001_mpesa_requests.py`; Modify `app/models/__init__.py`, `app/routers/pay.py`, `app/routers/invoices.py` (~327), `app/routers/mpesa.py` (lookup ~59); Test `tests/test_mpesa_requests.py`.
**Interfaces:** Produces model `MpesaRequest(invoice_id: str, checkout_request_id: str unique, amount: Numeric(15,2), created_at)`.
- [ ] Failing tests (patch `app.routers.pay.initiate_stk_push` / `app.routers.invoices.initiate_stk_push`; give the org M-Pesa credentials as in the probe; post the callback JSON `{"Body":{"stkCallback":{"ResultCode":0,"CheckoutRequestID":id,"CallbackMetadata":{"Item":[{"Name":"Amount","Value":N},{"Name":"MpesaReceiptNumber","Value":"R1"}]}}}}` to `/api/mpesa/callback`): `test_second_prompt_does_not_orphan_the_first_payment`; `test_each_public_prompt_is_recorded`; `test_owner_prompt_is_recorded`; `test_callback_still_finds_invoices_prompted_before_the_migration` (set only the legacy column via the db session); `test_callback_for_unknown_checkout_id_is_accepted_and_changes_nothing`.
- [ ] Run, confirm RED. Implement model, migration (`down_revision = "apv001_approvals"`), recording in both initiators (still set the legacy column), lookup via `mpesa_requests` then legacy fallback. Run, confirm GREEN.
- [ ] Verify migration: apply `alembic upgrade head` to a fresh scratch database `kastra_migcheck` (create and drop it; never touch dev or test data) or, if early migrations can't build from empty, stamp `apv001_approvals` and upgrade one step. Commit `fix(payments): track every M-Pesa prompt so a second one cannot orphan the first`.

### Task 2: Rate limits and email privacy (backend)
**Files:** Modify `app/routers/pay.py`, `app/routers/paystack.py`; Test `tests/test_invoices.py` (pay-page tests) and `tests/test_mpesa_requests.py`.
- [ ] Failing tests: GET page without code → `client_email is None`; with wrong code → None; with `public_pdf_code("invoice", id)` → the email; mpesa endpoint returns 429 within 25 calls (limiter on, as in the PDF tests); paystack initialize 429 within 40 calls; GET page 429 within 80 calls (all with `monkeypatch.setattr(limiter, "enabled", True); limiter.reset()` and reset after).
- [ ] RED, implement (`@limiter.limit(...)` + `request: Request` params; `t: str | None = None` on `get_public_invoice`; null the email unless `is_valid_public_pdf_code("invoice", id, t)`), GREEN, ruff. Commit `fix(security): rate-limit the public pay endpoints and hide client email from anonymous visitors`.

### Task 3: Frontend
**Files:** Modify `src/api/pay.js` (`getPublicInvoice(id, code)` → adds `params: {t}` when present), `src/pages/pay/PublicPayment.jsx` (pass `code` on first load and polls; store code with the back-link before the Paystack redirect), `src/pages/portal/PaystackVerify.jsx` (both "View Invoice / Receipt" links use `withCode`), Test `src/pages/pay/PublicPayment.test.jsx`, new `src/pages/portal/PaystackVerify.test.jsx`.
- [ ] Failing tests: `getPublicInvoice` called with the page's `t`; card email field starts empty when the API returns no email and prefilled when it does; after a stored code exists the "View Invoice / Receipt" link href ends `?t=<code>` (and keeps `back`).
- [ ] RED, implement, GREEN; `npx vitest run && npm run lint && npm run build`. Browser check on the throwaway backend (see earlier e2e scripts): anonymous GET shows no email, with code shows it, STK/paystack unaffected. Commit `fix(pay): pass the secret code through the pay page and the card-return page`.

### Task 4: Final
- [ ] Full backend suite + frontend suite/lint/build; secret scan of the diff; stop every process started. Do not push; report to Kelvin.
