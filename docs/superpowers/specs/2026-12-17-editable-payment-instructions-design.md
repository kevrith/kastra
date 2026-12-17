# Editable payment instructions — design

Date: 2026-12-17. Status: approved by Kelvin in conversation (approach and design).

## Intent and why

Every unpaid or partly paid invoice shows a "Payment Instructions" block that reads
"Pay via M-Pesa, Bank Transfer, or Cash. Use reference: <invoice id>". The wording is
hardcoded in four places and cannot be changed without a code change and a deploy:

- `kastra-backend/app/templates/document.html` (PDF)
- `kastra-frontend/src/components/documents/templates/ClassicTemplate.jsx`
- `kastra-frontend/src/components/documents/templates/VividTemplate.jsx`
- `kastra-frontend/src/components/documents/templates/ExecutiveTemplate.jsx`

Organizations need to say where and how to pay (Paybill, till, bank), and sometimes
need different wording on one particular invoice.

## Goals

- An organization sets default payment instructions in Settings.
- Each invoice can carry its own instructions, chosen on the create-invoice form.
- Changing the organization default later never rewrites the text on invoices that were already created.
- All four render sites show the same text.
- Invoices created before this change look exactly as they do today.

## Non-goals

- Editing the instructions on an invoice after it is created. There is no invoice edit
  endpoint today; adding one is a separate piece of work.
- Quotations. They have no payment block.
- Changing the public pay page's own payment flow. (Whether it shows the text is an open
  call below.)

## Anti-goals

- Old invoices silently changing wording.
- Placeholders showing up raw (`{reference}`) on a rendered document.

## Approaches considered

1. **Free text only**, one box per organization and per invoice. Simplest, but the user
   must retype Paybill/bank details in a layout of their own and cannot get a consistent look.
2. **Structured fields plus free text on the organization; the invoice stores a text
   snapshot.** Neat layout for the default, flexible per invoice, and old invoices stay
   stable. **Chosen** (Kelvin approved this shape).
3. **Structured fields on both the organization and every invoice.** Most consistent,
   but a long create-invoice form for a rare need.

## Design

### Organization default (Settings)

A "Payment instructions" section with optional fields, and a free-text box:

- M-Pesa Paybill number, account number or format
- M-Pesa Till number
- Bank name, account name, account number
- Extra text (free text)

Stored on the organization. The fields are composed into the instruction text (one line
per method that is filled in, then the extra text). *Builder's call:* storage as a single
JSON column, or one column per field; the fields are not queried individually.

### Per invoice (create-invoice form)

An optional "Payment instructions for this invoice" textarea, prefilled with the
organization's composed default. Whatever is in the box when the invoice is saved is
stored on the invoice as text. If the user clears it, the invoice stores nothing and
shows the built-in wording.

### Resolution when rendering

1. The invoice's stored text, if present.
2. Otherwise the built-in wording ("Pay via M-Pesa, Bank Transfer, or Cash. Use
   reference: …", and the "Balance of … remaining" variant for partial payments).

An invoice with no stored text never falls back to the organization's current default.
This is what keeps old invoices unchanged. (Calls for the new invoice: the create form
always prefills from the default, so new invoices normally have stored text.)

### Placeholders

Stored text may contain `{reference}` (the invoice id) and `{balance}` (the balance due,
formatted in the invoice currency). They are filled in when the document is drawn, not
when it is saved, so partial payments show the current balance. Unknown placeholders are
left as typed. Text is escaped when drawn; no HTML is allowed. Line breaks are kept.

### Shared rendering

One function in the backend (for the PDF) and one in the frontend (for the three
templates) do the placeholder fill and escape, with the same tests on both so the PDF and
the screen cannot disagree.

### Data and API

- New nullable text column on invoices; new organization column(s) per above. One
  Alembic migration; nothing is backfilled.
- Organization update and read schemas, invoice create and read schemas, and the
  document-render context carry the new fields.
- Length limit on the invoice text and the organization text (*builder's call:* 500 characters for the organization's extra text, 100 per structured
  field, and 1,500 for an invoice's text, which must hold the largest default an organization can compose, about 1,200).
- Only users who can already edit organization settings can change the default.

## Open calls (mine, Kelvin can overrule)

- **Pay page:** show the invoice's instructions on the public pay page? Proposed yes,
  as plain read-only text, because the page already shows the invoice. Needs a check
  that this does not expose anything the pay page hides from anonymous visitors today.
- **Field set** for the structured part is my proposal (Paybill, account, till, bank).
- **Clearing the box** means "use built-in wording", not "show nothing".

## Left to the builder

Column names and storage shape, exact Settings layout, wording of the form labels,
test layout. Follow the existing patterns in `Settings.jsx`, `InvoiceCreate.jsx`, and the
document templates. Landing page: per the standing rule, check whether `Landing.jsx`
should mention the feature.
