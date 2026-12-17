"""The PDF uses the layout the business picked in Settings, not always the classic one."""
import pytest
from sqlalchemy import update

from app.models.organization import Organization
from app.services import pdf_service
from app.services.pdf_service import generate_pdf, render_html
from app.utils.doc_links import public_pdf_code

_ITEMS = [{"description": "Consulting", "quantity": "10", "unit_price": "5000.00"}]
_LAYOUT_MARKERS = {"classic": 'data-template="classic"', "executive": 'data-template="executive"', "vivid": 'data-template="vivid"'}


async def _doc_and_org(client, headers, client_id, **invoice_extra):
    created = await client.post("/api/invoices", json={"client_id": client_id, "items": _ITEMS, **invoice_extra}, headers=headers)
    assert created.status_code == 201, created.text
    doc = (await client.get(f"/api/invoices/{created.json()['data']['id']}", headers=headers)).json()["data"]
    org = (await client.get("/api/organization", headers=headers)).json()["data"]
    return doc, org


@pytest.mark.parametrize("name", ["classic", "executive", "vivid"])
async def test_each_chosen_template_is_rendered(client, auth_headers, sample_client_id, name):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)

    html = render_html("invoice", doc, {**org, "document_template": name})

    assert _LAYOUT_MARKERS[name] in html
    for other, marker in _LAYOUT_MARKERS.items():
        if other != name:
            assert marker not in html


@pytest.mark.parametrize("chosen", [None, "", "fancy"])
async def test_an_unknown_or_missing_choice_falls_back_to_classic(client, auth_headers, sample_client_id, chosen):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)

    assert _LAYOUT_MARKERS["classic"] in render_html("invoice", doc, {**org, "document_template": chosen})


@pytest.mark.parametrize("name", ["classic", "executive", "vivid"])
async def test_every_layout_shows_the_same_document(client, auth_headers, sample_client_id, name):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)
    doc = {**doc, "notes": "Thanks for your business"}
    org = {**org, "document_template": name}

    html = render_html("invoice", doc, org)

    assert doc["id"] in html
    assert "Consulting" in html
    assert "Thanks for your business" in html
    assert "Grand Total" in html
    assert "Payment Instructions" in html


@pytest.mark.parametrize("name", ["classic", "executive", "vivid"])
async def test_every_layout_shows_charges_withholding_tax_and_what_is_payable(client, auth_headers, sample_client_id, name):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)
    doc = {**doc, "charges": [{"description": "Labour", "amount": "2500.00"}, {"description": "Transport", "amount": "500.00"}],
           "charges_total": "3000.00", "wht_amount": "1000.00", "wht_pct": "5", "lpo_number": "LPO-77"}
    html = render_html("invoice", doc, {**org, "document_template": name})

    assert "Transport" in html and "Other charges" in html and "Labour" in html
    assert "WHT (5%)" in html
    assert "Amount Payable" in html
    assert "LPO: LPO-77" in html


@pytest.mark.parametrize("name", ["classic", "executive", "vivid"])
async def test_no_payable_row_when_nothing_is_withheld(client, auth_headers, sample_client_id, name):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)

    assert "Amount Payable" not in render_html("invoice", doc, {**org, "document_template": name})


@pytest.mark.parametrize("name", ["classic", "executive", "vivid"])
async def test_real_pdfs_are_produced_for_invoice_and_quotation(client, auth_headers, sample_client_id, name):
    doc, org = await _doc_and_org(client, auth_headers, sample_client_id)
    org = {**org, "document_template": name}
    quote = (await client.post("/api/quotations", json={"client_id": sample_client_id, "items": _ITEMS}, headers=auth_headers)).json()["data"]
    quote_doc = (await client.get(f"/api/quotations/{quote['id']}", headers=auth_headers)).json()["data"]

    assert (await generate_pdf("invoice", doc, org))[:5] == b"%PDF-"
    assert (await generate_pdf("quotation", quote_doc, org))[:5] == b"%PDF-"


async def test_the_public_pdf_download_uses_the_businesss_template(client, auth_headers, sample_client_id, db_session, monkeypatch):
    doc, _ = await _doc_and_org(client, auth_headers, sample_client_id)
    await db_session.execute(update(Organization).values(document_template="executive"))
    await db_session.commit()
    seen = {}

    async def fake_html_to_pdf(html):
        seen["html"] = html
        return b"%PDF-fake"

    monkeypatch.setattr(pdf_service, "html_to_pdf", fake_html_to_pdf)

    resp = await client.get(f"/api/pay/{doc['id']}/pdf", params={"t": public_pdf_code("invoice", doc["id"])})

    assert resp.status_code == 200, resp.text
    assert _LAYOUT_MARKERS["executive"] in seen["html"]


async def test_the_client_quotation_download_uses_the_businesss_template(client, auth_headers, sample_client_id, db_session, monkeypatch):
    quote = (await client.post("/api/quotations", json={"client_id": sample_client_id, "items": _ITEMS}, headers=auth_headers)).json()["data"]
    await db_session.execute(update(Organization).values(document_template="vivid"))
    await db_session.commit()
    seen = {}

    async def fake_html_to_pdf(html):
        seen["html"] = html
        return b"%PDF-fake"

    monkeypatch.setattr(pdf_service, "html_to_pdf", fake_html_to_pdf)

    resp = await client.get(f"/api/portal/q/{quote['id']}/pdf", params={"t": public_pdf_code("quotation", quote["id"])})

    assert resp.status_code == 200, resp.text
    assert _LAYOUT_MARKERS["vivid"] in seen["html"]
