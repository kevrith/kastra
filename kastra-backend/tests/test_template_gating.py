"""Which document template a business may choose depends on its plan."""
import pytest
from sqlalchemy import update

from app.models.organization import Organization
from app.services.pdf_service import render_html
from app.utils.plan_limits import template_min_plan


async def _set_plan(db_session, plan, template=None):
    values = {"plan": plan}
    if template:
        values["document_template"] = template
    await db_session.execute(update(Organization).values(**values))
    await db_session.commit()


async def _choose(client, headers, template):
    return await client.put("/api/organization", json={"document_template": template}, headers=headers)


async def test_free_business_cannot_choose_a_business_plan_template(client, auth_headers):
    resp = await _choose(client, auth_headers, "vivid")

    assert resp.status_code == 403
    assert "Vivid" in resp.json()["detail"] and "Business" in resp.json()["detail"]
    org = (await client.get("/api/organization", headers=auth_headers)).json()["data"]
    assert org["document_template"] == "classic"


async def test_saving_settings_with_the_unchanged_template_is_always_fine(client, auth_headers):
    resp = await _choose(client, auth_headers, "classic")

    assert resp.status_code == 200, resp.text


async def test_starter_business_can_choose_executive(client, auth_headers, db_session):
    await _set_plan(db_session, "starter")

    resp = await _choose(client, auth_headers, "executive")

    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["document_template"] == "executive"


async def test_an_unknown_template_is_rejected(client, auth_headers, db_session):
    await _set_plan(db_session, "premium")

    assert (await _choose(client, auth_headers, "fancy")).status_code == 422


async def test_a_template_the_plan_no_longer_includes_keeps_working(client, auth_headers, db_session, sample_client_id):
    """Grandfathered: a free business already on Vivid keeps it, and re-saving settings does not break."""
    created = await client.post(
        "/api/invoices",
        json={"client_id": sample_client_id, "items": [{"description": "Work", "quantity": "1", "unit_price": "100.00"}]},
        headers=auth_headers,
    )
    doc = (await client.get(f"/api/invoices/{created.json()['data']['id']}", headers=auth_headers)).json()["data"]
    await _set_plan(db_session, "free", template="vivid")

    resave = await _choose(client, auth_headers, "vivid")
    org = (await client.get("/api/organization", headers=auth_headers)).json()["data"]

    assert resave.status_code == 200, resave.text
    assert 'data-template="vivid"' in render_html("invoice", doc, org)


@pytest.mark.parametrize("template,expected", [("classic", "free"), ("executive", "starter"), ("vivid", "business"), ("nope", None)])
def test_template_min_plan(template, expected):
    assert template_min_plan(template) == expected
