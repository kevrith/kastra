# Six document templates — design

Date: 2026-12-17. Status: approved by Kelvin in conversation ("yes do so").

## Intent
Invoices and quotations are the product a business's clients see. Grow the choice from 3 designs to 6 and
make all six genuinely good, so a business can pick one that looks like its brand. Upgrading a plan unlocks
more designs.

## Goals
- Three new designs, each built for the screen (React) and for the downloaded PDF (Jinja), looking the same in both.
- Polish the three existing designs (Classic, Executive, Vivid) so the six feel like one set: one type scale,
  consistent spacing, checked contrast, table header repeated on multi-page PDFs.
- Settings shows all six with preview thumbnails; templates a plan does not include are shown locked.

## Non-goals
- No per-business custom colours or fonts (a later feature). No change to what an invoice contains.
- No change to the email/receipt wording.

## The six
| # | Id | Look | Palette (saved `ui-palettes`) | Plans |
|---|----|------|-------------------------------|-------|
| 1 | classic | green rule, timeless | existing green | free and up |
| 2 | executive | slate header band, amber strip | existing slate/amber | starter and up |
| 3 | studio (new) | airy, mostly white, violet accent, rounded cards, cheap to print | Signal Violet #7A35FF + Mist Gray #F0F2F5 | starter and up |
| 4 | vivid | green gradient header, wave | existing green | business and up |
| 5 | artisan (new) | warm, serif headings, butter highlights | Clay Brown #6B352A + Soft Butter #FFF1A6 | business and up |
| 6 | evergreen (new) | deep green-graphite header, mint highlights | Forest Graphite #18251D + Acid Mint #B7FF72 | business and up |

Palette rules: text on the base colour is the accent and vice versa; no white on the light accents; neon mint is
a highlight only (never a large fill); dark fills only on headers/total bars so printing stays cheap.
Every text/background pair used is contrast-checked (>= 4.5:1 body, 3:1 large) in a test.

## Approaches considered
A. Copy a file per template (fast, but six near-identical 300-line files). B. Shared body + per-template
header/tokens (chosen). C. Screen renders the server PDF (big change, slow preview).

## Decisions (mine, flagged)
- Plan gating exists in `plan_limits.templates` but is enforced nowhere today (a free business can pick Vivid).
  Turn it on: choosing a template not in the plan is rejected (403 + upgrade message) and shown locked in Settings.
  **Existing selections are grandfathered**: a business already on a template its plan lacks keeps it rendering;
  it just cannot pick another locked one.
- Unknown template ids still fall back to classic.
- Screen and PDF share design values by convention; a test checks every template id exists as a React template,
  a Jinja template and a plan entry, so they cannot drift apart silently.

## Builder notes
Backend: `app/templates/document_<id>.html` extends `document_base.html`; `pdf_service.DOCUMENT_TEMPLATES`;
`utils/plan_limits.py`. Frontend: `src/components/documents/templates/<Name>Template.jsx`,
`InvoiceDocument.jsx`/`QuotationDocument.jsx` registries, Settings picker (`TEMPLATES`).
