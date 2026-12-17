# Pay page hardening (A + B)

Status: approved by Kelvin in conversation, 2026-12-17 ("do A and B first"). C (compulsory code on new invoices) is deferred.

## Intent
The public pay endpoints are open to anyone who guesses a sequential invoice number. Confirmed by a probe:
- `POST /api/pay/{id}/mpesa` sends an STK prompt to any phone, unlimited (40/40 succeeded).
- Each prompt overwrites `invoices.mpesa_checkout_request_id`, so an earlier prompt that the client then pays no longer matches the invoice in `/api/mpesa/callback`: money reaches the till, the invoice is never marked paid. A client who taps Pay twice causes this without any attacker.
- `GET /api/pay/{id}` returns the client's email to anyone.
- After a card payment the "View Invoice / Receipt" link drops the secret code, so the client loses the PDF button.

## A - safe now (no old link breaks)
1. Rate limits per IP: `GET /api/pay/{id}` 60/minute (the page polls every 4 s while waiting for M-Pesa); `POST /api/pay/{id}/mpesa` "5/minute;20/hour"; `POST /api/paystack/initialize` "10/minute;30/hour".
2. `client_email` in the public invoice response is returned only when the request carries a valid code (`?t=`, same code as the PDF links). Without it the field is null and the card form asks the client to type their email.
3. Card return: the pay page remembers the code in sessionStorage next to the existing back-link, and the card-return page's "View Invoice / Receipt" links re-attach it.

## B - never lose a payment
New table `mpesa_requests(id uuid pk, invoice_id fk, checkout_request_id unique, amount numeric, created_at)`. Every STK push (public pay page and the owner's mpesa-pay) records a row and still writes the legacy column. The callback finds the invoice by `mpesa_requests` first and falls back to the legacy column (prompts sent before this deploy). Two successful prompts are both recorded as payments (the money really arrived twice), which is correct.

## Non-goals
Compulsory code for new invoices (C); M-Pesa cents truncation; the receipt-email `pdf_bytes` bug (reported separately).

## Constraints
Alembic migration chained on the single head `apv001_approvals`; production runs `alembic upgrade head` on deploy. Commit on main, no branches, no Co-Authored-By, no secrets.
