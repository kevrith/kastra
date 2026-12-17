# Six Document Templates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Grow the document designs from 3 to 6 (screen and PDF), polish the existing 3, and enforce which plan unlocks which design.

**Architecture:** Frontend: one shared `DocumentBody` renders everything under the header from a theme (colours and a few layout switches); each template file supplies only its header and theme. Backend: `document_<id>.html` extends `document_base.html` (already the pattern). One frontend registry (`templates/index.js`) is the single list used by the documents and Settings. A sync test ties registry, Jinja files and plan lists together.

**Tech Stack:** React + inline styles, vitest; FastAPI, Jinja2, WeasyPrint, pytest.

**Spec:** `docs/superpowers/specs/2026-12-17-six-document-templates-design.md`

## Global Constraints
- Commit on `main`; no branches; never add `Co-Authored-By`; never commit `.env` or secrets. Commit only your own files by explicit path (another Claude session edits this repo: never `git add -A`, never touch its uncommitted files such as `tests/test_quotations.py`).
- Backend tests: `PATH=/tmp/claude-1000/s/113147042410/scratchpad/venv/bin:$PATH ./scripts/run-tests.sh <args>` from `kastra-backend/`; it refuses to run while another run holds `kastra_test` (wait and retry). Frontend: `npx vitest run && npm run lint && npm run build` (lint baseline: 0 errors, 87 warnings).
- Palettes (hex values in ONE place per side: `themes.js` on screen, the Jinja `theme_css` block on the PDF; no raw hex elsewhere): Studio Signal Violet `#7A35FF` + Mist Gray `#F0F2F5`; Artisan Clay Brown `#6B352A` + Soft Butter `#FFF1A6`; Evergreen Forest Graphite `#18251D` + Acid Mint `#B7FF72`. Text on the base colour is the accent and vice versa. White text only on Signal Violet / dark bases, never on the light accents. Acid Mint is a highlight (numbers, thin rules, small badges on dark), never a large fill and never text on white. Dark fills only on the header and the grand-total bar.
- Plans: classic = free+; executive, studio = starter+; vivid, artisan, evergreen = business+ (premium has all). Existing selections are grandfathered (a business already on a template its plan lacks keeps it rendering; it just cannot choose another locked one). Unknown ids fall back to classic.
- Screen and PDF must show the same fields; every theme keeps charges, WHT, deposit, LPO, payment blocks, eTIMS QR, signature, footer.

## Review Focus
- A free business re-saving Settings (the form sends `document_template` unchanged) must not get a 403 (Task 1).
- A business on a template its plan lacks still renders it on screen and in the PDF (Task 1).
- A long invoice (30 lines) paginates with the table header repeated and no totals/notes box split (Task 6).
- Quotations render in every template too, with and without `authorised_by` (Tasks 3-5).
- Logo image missing/present, very long business and client names do not break the header (Tasks 3-5).

---

### Task 1: Enforce plans on template choice
**Files:** Modify `kastra-backend/app/routers/organization.py`, `kastra-backend/app/utils/plan_limits.py`; Test `kastra-backend/tests/test_template_gating.py`.
**Interfaces:** Produces `plan_limits.template_min_plan(template_id) -> str | None` (lowest plan whose `templates` contains it) and the rule in `PUT/PATCH /api/organization`: when `document_template` is present and differs from the stored one, it must be in `pdf_service.DOCUMENT_TEMPLATES` (else 422) and in the org plan's `templates` (else 403, detail `"The <Name> template is available on the <Plan> plan and above."`). An unchanged value always passes.
- [ ] Tests (`test_template_gating.py`): free org choosing `vivid` -> 403 whose detail names Business; free org re-sending its current `classic` -> 200; starter choosing `executive` -> 200; unknown id `fancy` -> 422; an org whose stored template is `vivid` on the free plan (set via db) can re-save `vivid` -> 200 and `render_html` still renders vivid; `template_min_plan("executive") == "starter"`, `template_min_plan("nope") is None`.
- [ ] Run -> RED. Implement `template_min_plan` (iterate plans in order free, starter, business, premium) and the check in the update handler (look up the org's plan in `PLANS`; unknown plan falls back to free). Run -> GREEN; run `tests/test_organization.py` too.
- [ ] Commit `feat(templates): only allow template choices the plan includes`.

### Task 2: Shared document body, themes, registry; polish the existing 3
**Files:** Create `kastra-frontend/src/components/documents/themes.js`, `.../DocumentBody.jsx`, `.../templates/index.js`, `kastra-frontend/src/utils/contrast.js`; Modify `ClassicTemplate.jsx`, `ExecutiveTemplate.jsx`, `VividTemplate.jsx`, `InvoiceDocument.jsx`, `QuotationDocument.jsx`; Test `src/utils/contrast.test.js`, `src/components/documents/themes.test.js`, `src/components/documents/DocumentBody.test.jsx`.
**Interfaces:** `contrast(fgHex, bgHex) -> number` (WCAG 2.x ratio). `themes.js` exports `THEMES: Record<id, {ink, muted, line, accent, accentText, headBg, headText, tableHead:{bg,text}, grandBg, grandText, grandAccent, badge:{paid,partial,unpaid,...}, radius, font, variant:{table:"rule"|"filled"|"zebra"|"soft", totals:"plain"|"box"|"card", footer:"line"|"band"}, pairs:[[fg,bg,min,"label"],...]}>`. `DocumentBody({ doc, org, type, theme })` renders from Bill To down to the footer (bill-to row with status, items table, charges, totals, notes, partial/paid/instruction blocks, eTIMS QR, signature, footer) and is the only place that knows invoice fields. `templates/index.js` exports `TEMPLATES: Record<id, Component>` and `TEMPLATE_META: [{id, name, description, minPlan}]` (order = Settings order). Each `<Name>Template({org, doc, type})` renders its own header then `<DocumentBody theme={THEMES[id]} .../>`.
- [ ] Tests first: `contrast("#000000","#ffffff") === 21` and a known mid pair; for every theme every entry in `pairs` meets its `min` (this is the contrast gate for all later themes); `DocumentBody` for an invoice shows items, `Charges`, `WHT`, `Amount Payable`, payment instructions (custom text from `resolvePaymentInstructions`), the eTIMS block and quotation signature only for quotations with `authorised_by`; a paid invoice shows no Payment Instructions block.
- [ ] RED; implement by lifting the duplicated body out of the three existing templates into `DocumentBody` (behaviour unchanged first), then express Classic/Executive/Vivid as themes. Polish while doing so: one type scale (13/12/11/10 px), 8px spacing rhythm, `tabular-nums` on money columns, long names wrap (`overflowWrap:"anywhere"`), logo images `objectFit:"contain"`. Keep existing frontend tests green. Registry replaces the maps in `InvoiceDocument.jsx`/`QuotationDocument.jsx`.
- [ ] Visual check: render each template to static HTML with a throwaway `vite-node`/vitest script into the scratchpad and screenshot with the Chromium at `~/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome --headless --screenshot`; look at them.
- [ ] `npx vitest run && npm run lint && npm run build`; commit `refactor(documents): one shared body for all templates, themes, registry`.

### Task 3: Studio (screen + PDF)
**Files:** Create `kastra-frontend/src/components/documents/templates/StudioTemplate.jsx`, `kastra-backend/app/templates/document_studio.html`; Modify `themes.js`, `templates/index.js`, `kastra-backend/app/services/pdf_service.py` (`DOCUMENT_TEMPLATES`), `kastra-backend/app/utils/plan_limits.py` (starter, business, premium lists); Test `kastra-backend/tests/test_template_sync.py` (create here), extend `test_pdf_templates.py`, `themes.test.js`.
**Interfaces:** Consumes Task 2's `THEMES`, `DocumentBody`, `TEMPLATE_META`. Produces id `studio`, min plan `starter`.
Design: white page, generous whitespace; header = logo + business left, right a Mist Gray rounded meta card (date, due, ref, LPO) with a violet pill reading INVOICE/QUOTATION and the number in large violet; Bill To in a Mist Gray rounded card; table with no fills, hairline rules, violet small-caps column heads; totals as a Mist Gray card whose grand-total row is a Signal Violet pill with white text; violet hairline footer. Theme `pairs`: violet on mist >= 4.5, white on violet >= 4.5, ink on white >= 7, ink on mist >= 7.
- [ ] Tests first: `test_template_sync.py` asserts for every id in `pdf_service.DOCUMENT_TEMPLATES`: `document_<id>.html` exists, every plan's `templates` is a subset, and (reads `kastra-frontend/src/components/documents/templates/index.js` text) the id appears in the frontend registry; `test_pdf_templates.py` parametrises over `DOCUMENT_TEMPLATES` already (extend its three hard-coded lists to use the constant) and adds: html contains the theme's base hex (`#7A35FF`); long business name + no logo + a 30-line invoice still produce a PDF; quotation with and without `authorised_by`.
- [ ] RED; build screen template and Jinja theme to the design above (Jinja: `{% extends "document_base.html" %}`, override `theme_css`, `masthead`/`header`, `billto`, `footer` as the existing themes do).
- [ ] Render the PDF with the scratchpad `gen.py` approach and screenshot the screen version; look at both and fix anything off. Tests green (`tests/test_pdf_templates.py tests/test_template_sync.py tests/test_template_gating.py`, vitest). Commit `feat(templates): Studio template`.

### Task 4: Artisan (screen + PDF)
**Files / Interfaces:** same shape as Task 3 with id `artisan`, min plan `business`, files `ArtisanTemplate.jsx`, `document_artisan.html`; add to registry, `DOCUMENT_TEMPLATES`, business + premium plan lists.
Design: header = Clay Brown band, business name in a serif display face (`Georgia, "Iowan Old Style", serif`) in Soft Butter, number in butter; thin butter rule under the band; Bill To plain with a clay left rule; table head = Soft Butter fill with Clay Brown text, rows separated by dotted clay-tint lines; totals right-aligned, grand-total bar Clay Brown with Soft Butter text; Notes in a Soft Butter box with clay text; footer centred, serif italic. Theme `pairs`: butter on clay >= 4.5, clay on butter >= 4.5, ink on white >= 7.
- [ ] Same test/RED/build/visual/commit cycle as Task 3 (`#6B352A` presence test; long-name and 30-line cases; quotation signature). Commit `feat(templates): Artisan template`.

### Task 5: Evergreen (screen + PDF)
**Files / Interfaces:** id `evergreen`, min plan `business`, `EvergreenTemplate.jsx`, `document_evergreen.html`.
Design: Forest Graphite header band with white business name, doc number in Acid Mint (highlight), status as a small mint badge with graphite text; a 3px mint rule under the band; body white; table head light grey with graphite text and a graphite bottom rule; key amounts (grand total) on a graphite bar with the amount in mint; "Amount Payable"/balance rows use graphite, never mint on white; footer thin rule. Theme `pairs`: mint on graphite >= 4.5, graphite on mint >= 4.5, white on graphite >= 7, ink on white >= 7. A test asserts mint is never used as a text colour on a light background (scan the theme: any `text` equal to `#B7FF72` must sit on `headBg`/`grandBg`).
- [ ] Same cycle. Commit `feat(templates): Evergreen template`.

### Task 6: PDF polish for all six
**Files:** Modify `kastra-backend/app/templates/document_base.html` and the theme templates; Test `kastra-backend/tests/test_pdf_templates.py`.
- [ ] Tests first (parametrised over `DOCUMENT_TEMPLATES`): a 30-line invoice renders to 2+ pages (use `pdfinfo`-free check: count `/Type /Page` objects) and the HTML marks the table header to repeat (`thead { display: table-header-group }`); page footer shows `Page X of Y` (`@page { @bottom-center { content: ... counter(page) ... counter(pages) } }` present in the CSS); one type scale (no font-size outside 9/10/11/12/13/15/16/20/24/26/28 in the base CSS).
- [ ] Implement; render the 30-line sample for all six and look at page 1 and 2 of each (no split totals/notes, header repeated, page numbers visible). Commit `feat(pdf): repeated table header, page numbers and one type scale in every template`.

### Task 7: Settings picker with six designs and plan locks
**Files:** Modify `kastra-frontend/src/pages/Settings.jsx` (+ small previews), Test `kastra-frontend/src/pages/Settings.test.jsx` (create or extend).
**Interfaces:** Consumes `TEMPLATE_META` (id, name, description, minPlan) and `PLAN_LABELS`; plan from `useAuth().user.organization.plan`.
- [ ] Tests first: all six names listed in `TEMPLATE_META` order; on a free plan only Classic is selectable, the others show a lock and "Starter"/"Business" label and clicking them does not call `updateOrganization` but opens the upgrade prompt; on business all six selectable and clicking Studio calls `updateOrganization` with `document_template: "studio"`; a business already on `vivid` while on the free plan shows Vivid as Active (grandfathered); a 403 from the API shows its message instead of failing silently.
- [ ] Replace the inline `TEMPLATES` array with `TEMPLATE_META` + a small SVG thumbnail per id (colours from `THEMES`, not new hex), grid `sm:grid-cols-3`, locked cards dimmed with a lock icon. Commit `feat(settings): choose among six templates, locked ones show the plan that unlocks them`.

### Task 8: Copy and final checks
**Files:** Modify `kastra-frontend/src/pages/Landing.jsx` ("All 3 templates" -> "All 6 templates", Starter/free lines), `Help.jsx`/`Docs.jsx` where templates are described.
- [ ] Update copy (grep `3 templates`, `Classic template`, `template`); run backend suites touched plus frontend `npx vitest run && npm run lint && npm run build`; secret scan of the diff; commit `docs(landing): six templates`. Do not push unless asked.
