# Editable Payment Instructions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an organization set default payment instructions in Settings, and let each new invoice carry its own text, shown on the PDF and all three on-screen templates.

**Architecture:** The organization stores structured fields plus free text; the backend composes them into one default text (single source of truth, returned to the frontend as `payment_instructions_default`). Every new invoice stores a text snapshot in `invoices.payment_instructions`. Renderers (Jinja for the PDF, one JS helper for the React templates) fill `{reference}` and `{balance}` at draw time and fall back to today's wording when the invoice has no stored text.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, Pydantic v2, Jinja2/WeasyPrint, pytest (backend, run from `kastra-backend/`); React, Vite, vitest (frontend, `npx vitest run <path>` from `kastra-frontend/`).

**Spec:** `docs/superpowers/specs/2026-12-17-editable-payment-instructions-design.md`

## Global Constraints

- Invoices with no stored text must render exactly today's wording: "Pay via M-Pesa, Bank Transfer, or Cash. Use reference: {id}" and the partial variant "Balance of {amount} remaining. Pay via M-Pesa, Bank Transfer, or Cash. Reference: {id}".
- An invoice with no stored text never falls back to the organization's current default.
- Length limit 1,000 characters on invoice text; 500 on the organization's extra text; 100 on each structured field.
- Placeholders are exactly `{reference}` (invoice id) and `{balance}` (balance due in the invoice currency); anything else in braces is left as typed. Filled at draw time, never at save time.
- Text is never treated as HTML. Line breaks are kept (`white-space: pre-line`).
- Quotations are untouched.
- Commit on `main`; no branches. No `Co-Authored-By` line in commits. No secrets in any file.

## Review Focus

- Text containing `<script>`, `&`, or quotes must come out escaped on the PDF and the screen (tests in Tasks 4 and 5).
- Text with a literal `{curly}` that is not a placeholder, or a `{reference}` typed twice, must render sensibly (Task 1, Task 5).
- A whitespace-only box on the create form must mean "built-in wording", not a blank block (Task 3).
- Invoices created by quotation convert and by the recurring scheduler must get the organization default, not the generic line (Task 3).
- A partial payment must show the *current* balance in `{balance}`, not the balance at creation (Task 4, Task 5).

---

### Task 1: Compose and fill helpers

**Files:**
- Create: `kastra-backend/app/utils/payment_instructions.py`
- Test: `kastra-backend/tests/test_payment_instructions.py`

**Interfaces:**
- Produces: `MAX_INVOICE_TEXT = 1000`; `normalize(text: str | None) -> str | None` (strip; blank becomes `None`); `compose_default(org) -> str | None` (reads attributes `payment_paybill`, `payment_paybill_account`, `payment_till`, `payment_bank_name`, `payment_bank_account_name`, `payment_bank_account_number`, `payment_extra_text` with `getattr(..., None)`, so it works on the ORM row and on `OrganizationOut`); `fill(text: str, reference: str, balance: str) -> str`.

- [ ] **Step 1: Write failing tests** in `tests/test_payment_instructions.py`, using `types.SimpleNamespace` for `org`:
  - `compose_default` with paybill `123456` and account `INV` returns lines `"M-Pesa Paybill: 123456, Account: INV"` then `"Use reference: {reference}"`, joined by `"\n"`.
  - Till only: `"M-Pesa Till: 98765\nUse reference: {reference}"`.
  - Bank with all three: `"Bank: KCB, Account name: Acme Ltd, Account no: 1234567"`; bank with only a name: `"Bank: KCB"`.
  - Order is paybill, till, bank, extra text, then the reference line.
  - Extra text containing `{reference}` suppresses the appended reference line.
  - Whitespace-only fields are ignored; nothing set returns `None` (no reference line alone).
  - `fill("Pay {balance} ref {reference} {reference} {other}", "INV-1", "KSh 500.00") == "Pay KSh 500.00 ref INV-1 INV-1 {other}"`.
  - `normalize("  ")` and `normalize(None)` are `None`; `normalize(" a ")` is `"a"`.
- [ ] **Step 2: Run** `pytest tests/test_payment_instructions.py -v`; expect FAIL (module missing).
- [ ] **Step 3: Implement** the four names above. `fill` uses `str.replace` for the two placeholders (not `str.format`, so stray braces are safe).
- [ ] **Step 4: Run** the same command; expect PASS.
- [ ] **Step 5: Commit** `git add kastra-backend/app/utils/payment_instructions.py kastra-backend/tests/test_payment_instructions.py && git commit -m "feat(invoices): helpers to compose and fill payment instructions"`.

### Task 2: Organization fields, migration, API

**Files:**
- Modify: `kastra-backend/app/models/organization.py`, `kastra-backend/app/schemas/organization.py`
- Create: `kastra-backend/alembic/versions/pin001_payment_instructions.py` (revision `pin001_payment_instructions`, `down_revision = "mpr001_mpesa_requests"`; also adds the invoice column from Task 3 so there is one migration)
- Test: `kastra-backend/tests/test_organization.py`

**Interfaces:**
- Consumes: `compose_default`, `normalize` (Task 1).
- Produces: nullable columns on `Organization`: `payment_paybill`, `payment_paybill_account`, `payment_till`, `payment_bank_name`, `payment_bank_account_name`, `payment_bank_account_number` (all `String(100)`), `payment_extra_text` (`Text`). Same seven names, `str | None`, on `OrganizationUpdate` (max lengths per Global Constraints; a validator runs `normalize` so `""` is stored as `NULL`) and on `OrganizationOut`. `OrganizationOut.payment_instructions_default: str | None` is a `@computed_field` that calls `compose_default(self)`. The migration also adds nullable `invoices.payment_instructions` (`Text`).

- [ ] **Step 1: Write failing tests** in `test_organization.py`:
  - `test_payment_instructions_default_is_composed_from_fields`: PUT paybill `123456`, account `INV`, extra `Call 0700 000 000` returns `payment_instructions_default == "M-Pesa Paybill: 123456, Account: INV\nCall 0700 000 000\nUse reference: {reference}"`.
  - `test_blank_payment_field_is_cleared`: PUT paybill `123456`, then PUT paybill `"  "`; GET shows `payment_paybill is None` and `payment_instructions_default is None`.
  - `test_payment_extra_text_over_500_chars_is_rejected` expects 422.
  - `test_payment_instructions_are_per_org`: org A sets a till; `other_org_headers` GET shows `payment_till is None`.
- [ ] **Step 2: Run** `pytest tests/test_organization.py -k payment -v`; expect FAIL.
- [ ] **Step 3: Implement** model columns, schemas, and the migration (`upgrade` adds the eight columns, `downgrade` drops them). Check how tests build the schema (`conftest.py` `_wipe_and_create`); if it uses `Base.metadata.create_all`, no extra test setup is needed.
- [ ] **Step 4: Run** `pytest tests/test_organization.py -v` (whole file, to catch regressions); expect PASS. Also run `alembic heads` and confirm exactly one head, `pin001_payment_instructions`.
- [ ] **Step 5: Commit** the model, schema, migration, and test files with message `feat(settings): organization payment instruction fields`.

### Task 3: Store instructions on invoices

**Files:**
- Modify: `kastra-backend/app/models/invoice.py`, `kastra-backend/app/schemas/invoice.py`, `kastra-backend/app/routers/invoices.py` (`create_invoice`), `kastra-backend/app/routers/quotations.py` (convert, `Invoice(` near line 459), `kastra-backend/app/services/scheduler.py` (`_fire_recurring_invoices`, `Invoice(` near line 261)
- Test: `kastra-backend/tests/test_invoices.py`

**Interfaces:**
- Consumes: `compose_default`, `normalize`, `MAX_INVOICE_TEXT` (Task 1); the `invoices.payment_instructions` column (Task 2's migration).
- Produces: `Invoice.payment_instructions: Mapped[str | None]`; `InvoiceCreate.payment_instructions: str | None = Field(None, max_length=1000)`; `InvoiceOut.payment_instructions: str | None = None`.

Rule in `create_invoice`: field absent (`None`) means store `compose_default(org)`; a string is stored as `normalize(value)` (so `""` or whitespace stores `NULL`, meaning built-in wording). Convert and the scheduler store `compose_default(org)` (the scheduler must load the organization; follow how it already reads org data, if at all).

- [ ] **Step 1: Write failing tests** in `test_invoices.py` (create invoices with `POST /api/invoices` using `_ITEMS` and `sample_client_id`):
  - `test_new_invoice_snapshots_org_default`: set a till on the org, create an invoice without the field, assert `payment_instructions == "M-Pesa Till: 98765\nUse reference: {reference}"`.
  - `test_changing_default_later_does_not_rewrite_invoice`: after the above, change the till to `11111`, GET the invoice, text still says `98765`.
  - `test_invoice_override_is_stored`: create with `"payment_instructions": "Pay cash on site"`; stored as sent.
  - `test_blank_override_means_builtin_wording`: create with `"   "` while the org has a default; stored value is `None`.
  - `test_override_over_1000_chars_is_rejected` expects 422.
  - `test_converted_invoice_gets_org_default`: use `_setup_invoice` after setting a till; invoice has the default.
  - `test_org_without_default_leaves_invoice_text_empty`: stored `None`.
  - Scheduler: if `tests/test_recurring_invoices.py` already exercises `_fire_recurring_invoices`, add the same default-snapshot assertion there; otherwise cover it by a direct call following that file's pattern.
- [ ] **Step 2: Run** `pytest tests/test_invoices.py tests/test_recurring_invoices.py -k "payment_instructions or default or override or blank" -v`; expect FAIL.
- [ ] **Step 3: Implement** the column, schema fields, and the three creation sites.
- [ ] **Step 4: Run** `pytest tests/test_invoices.py tests/test_recurring_invoices.py tests/test_quotations.py -v`; expect PASS.
- [ ] **Step 5: Commit** with message `feat(invoices): store payment instructions on each invoice`.

### Task 4: PDF rendering

**Files:**
- Modify: `kastra-backend/app/services/pdf_service.py` (`_build_context`), `kastra-backend/app/templates/document.html` (the block at the "Payment instructions (unpaid/partial)" comment)
- Test: `kastra-backend/tests/test_payment_instructions.py` (add a section)

**Interfaces:**
- Consumes: `fill` (Task 1); `InvoiceOut.payment_instructions` (Task 3), which reaches the PDF automatically because every PDF caller dumps `InvoiceOut`.
- Produces: context key `payment_instructions_text: str | None` = `fill(doc["payment_instructions"], doc["id"], money(balance_due, currency))` when the stored text is non-blank, else `None`. Use `_money_filter` for the balance.

Template: when `payment_instructions_text` is set, render it in the same `.block` with `style="font-size:12px;white-space:pre-line"` (autoescape stays on, no `|safe`); otherwise keep the existing markup unchanged.

- [ ] **Step 1: Write failing tests**, building the doc by creating an invoice through the API, fetching `GET /api/invoices/{id}` and the org via `GET /api/organization`, then calling `render_html("invoice", doc, org)`:
  - Stored text `"Till 98765\nRef {reference}"` renders `Till 98765`, `Ref <invoice id>` and no `{reference}`.
  - Stored text `<script>alert(1)</script> & co` renders `&lt;script&gt;` and never a raw `<script>`.
  - `{balance}` on a partial invoice (`doc["amount_paid"]` edited in the dict) shows the current balance via the `money` format.
  - No stored text still renders `Pay via M-Pesa, Bank Transfer, or Cash.`, in both unpaid and partial variants.
  - A paid invoice shows no instructions block.
- [ ] **Step 2: Run** `pytest tests/test_payment_instructions.py -v`; expect the new tests FAIL.
- [ ] **Step 3: Implement** the context key and template change.
- [ ] **Step 4: Run** `pytest tests/test_payment_instructions.py tests/test_invoices.py -v`; expect PASS.
- [ ] **Step 5: Commit** with message `feat(pdf): render stored payment instructions on invoice PDFs`.

### Task 5: On-screen templates

**Files:**
- Create: `kastra-frontend/src/utils/paymentInstructions.js`, `kastra-frontend/src/utils/paymentInstructions.test.js`
- Modify: `kastra-frontend/src/components/documents/templates/ClassicTemplate.jsx` (near line 259), `VividTemplate.jsx` (near 269), `ExecutiveTemplate.jsx` (near 264)

**Interfaces:**
- Produces: `fillPaymentInstructions(text, reference, balance) => string` (same rule as the backend `fill`); `resolvePaymentInstructions(doc) => string | null` returns `null` when `doc.payment_instructions` is blank, else the filled text using `doc.id` and `money(doc.balance_due, doc.currency)` from `src/utils/formatters.js`.

In each template, when `resolvePaymentInstructions(doc)` is non-null, render it as a text child of a `div` with `style={{ whiteSpace: "pre-line" }}` in place of the existing inner content, keeping the template's own wrapper styling; otherwise leave the existing JSX untouched. Render as text only; never `dangerouslySetInnerHTML`.

- [ ] **Step 1: Write failing tests** in `paymentInstructions.test.js`: the same fill case as Task 1 (`"Pay {balance} ref {reference} {reference} {other}"` becomes `"Pay KSh 500.00 ref INV-1 INV-1 {other}"` via `fillPaymentInstructions`); `resolvePaymentInstructions` returns `null` for `undefined`, `""` and `"  "`; returns `"Ref INV-9, owe KSh 250.00"` for text `"Ref {reference}, owe {balance}"` with `{id:"INV-9", balance_due:"250.00", currency:"KES"}`. Add a render test for each of the three templates (testing-library, `type="invoice"`, an unpaid doc with `payment_instructions: "<b>x</b> {reference}"`): the text `<b>x</b> INV-9` appears literally and no `b` element exists; with no stored text the text `Pay via M-Pesa, Bank Transfer, or Cash.` is present. Build the doc and org props with the minimum fields each template reads; copy a fixture shape from the existing `PublicPayment.test.jsx` style where it helps.
- [ ] **Step 2: Run** `npx vitest run src/utils/paymentInstructions.test.js`; expect FAIL.
- [ ] **Step 3: Implement** the helper and the three template edits.
- [ ] **Step 4: Run** `npx vitest run`; expect all PASS.
- [ ] **Step 5: Commit** with message `feat(invoices): show stored payment instructions in on-screen templates`.

### Task 6: Settings section and create-invoice box

**Files:**
- Modify: `kastra-frontend/src/pages/Settings.jsx` (org state near line 173, load near 324, a new section after "Default Quotation Validity" near line 740), `kastra-frontend/src/pages/invoices/InvoiceCreate.jsx` (load org, new state, payload near line 190)
- Test: `kastra-frontend/src/pages/Settings.test.jsx`, `kastra-frontend/src/pages/invoices/InvoiceCreate.test.jsx` (new; follow the mocking style of `src/pages/pay/PublicPayment.test.jsx` and `renderWithRouter` from `src/test/utils.jsx`)

**Interfaces:**
- Consumes: the seven org fields and `payment_instructions_default` from `GET /api/organization` (Task 2); `payment_instructions` on `POST /api/invoices` (Task 3).

Settings: a "Payment Instructions" group of seven inputs (labels: M-Pesa Paybill, Paybill account, M-Pesa Till, Bank name, Bank account name, Bank account number; "Extra text" as a textarea with a hint that `{reference}` and `{balance}` are filled in automatically), saved by the existing "Save Business Profile" button; load with `?? ""`.

InvoiceCreate: fetch `getOrganization()` on mount; textarea "Payment instructions for this invoice (optional)" prefilled once with `payment_instructions_default ?? ""` (do not overwrite what the user has typed if the fetch resolves late). Submit sends `payment_instructions: <textarea value>`, always as a string (so a cleared box sends `""`, which the backend treats as built-in wording).

- [ ] **Step 1: Write failing tests:** Settings: after loading an org with `payment_till: "98765"`, the Till input shows it; typing a paybill and saving calls `updateOrganization` with `payment_paybill` set. InvoiceCreate: with the org mock returning `payment_instructions_default: "M-Pesa Till: 98765\nUse reference: {reference}"`, the textarea shows that text; clearing it and submitting calls `createInvoice` with `payment_instructions: ""`; leaving it calls with the default text; a late-resolving org fetch does not overwrite typed text.
- [ ] **Step 2: Run** `npx vitest run src/pages/Settings.test.jsx src/pages/invoices/InvoiceCreate.test.jsx`; expect FAIL.
- [ ] **Step 3: Implement** both pages.
- [ ] **Step 4: Run** `npx vitest run`; expect all PASS. Run `npm run lint` and fix new warnings.
- [ ] **Step 5: Commit** with message `feat(settings): edit payment instructions per organization and per invoice`.

### Task 7: Public pay page (open call from the spec: drop this task if Kelvin says no)

**Files:**
- Modify: `kastra-backend/app/routers/pay.py` (`PublicInvoiceOut`, the handler near line 62), `kastra-frontend/src/pages/pay/PublicPayment.jsx`
- Test: `kastra-backend/tests/test_pay_public.py`, `kastra-frontend/src/pages/pay/PublicPayment.test.jsx`

**Interfaces:**
- Consumes: `fill` (Task 1), `Invoice.payment_instructions` (Task 3), and the existing `is_valid_public_pdf_code("invoice", inv.id, t)` check the handler already uses for `client_email`.
- Produces: `PublicInvoiceOut.payment_instructions: str | None = None`, already filled with reference and balance, and returned **only** when the visitor presented a valid secret code `t`; otherwise `None` (the same rule that hides client email from anonymous visitors, per the recent hardening).

The page shows it as a read-only text block (`whitespace-pre-line`, text only) above the pay buttons when present and the invoice is not paid.

- [ ] **Step 1: Write failing tests:** backend: with a valid `t`, `GET /api/pay/{id}` includes the filled text; without `t` or with a wrong `t`, `payment_instructions` is `None` and the rest of the payload is unchanged; a paid invoice returns `None`. Frontend: text appears when present, and is absent when `null`.
- [ ] **Step 2: Run** `pytest tests/test_pay_public.py -v` and `npx vitest run src/pages/pay`; expect the new tests FAIL.
- [ ] **Step 3: Implement** the field and the block.
- [ ] **Step 4: Run** both commands; expect PASS.
- [ ] **Step 5: Commit** with message `feat(pay): show invoice payment instructions to clients who have the secret link`.

### Task 8: Landing page and final check

**Files:**
- Modify: `kastra-frontend/src/pages/Landing.jsx`

- [ ] **Step 1:** Per the standing rule, extend the invoices feature description near line 14 with one short sentence about custom payment instructions (Paybill, till, bank) set once and editable per invoice. Keep the existing copy otherwise.
- [ ] **Step 2:** Run the full suites: `pytest` in `kastra-backend/` and `npx vitest run` in `kastra-frontend/`; expect all PASS.
- [ ] **Step 3:** Scan the diff for secrets (`git diff main~8 -- . | grep -iE "password|secret|key|token"` and read any hits); expect none that are real.
- [ ] **Step 4: Commit** `feat(landing): mention custom payment instructions`.
