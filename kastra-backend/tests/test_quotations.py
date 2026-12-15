from decimal import Decimal

from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ITEMS_SIMPLE = [
    {"description": "Web design", "quantity": "5", "unit_price": "10000.00"},
]

_ITEMS_MULTI = [
    {"description": "Logo design", "quantity": "1", "unit_price": "15000.00"},
    {"description": "Branding kit", "quantity": "2", "unit_price": "8000.00"},
]


async def _create_quotation(client, auth_headers, client_id, items=None, notes=None):
    payload = {"client_id": client_id, "items": items or _ITEMS_SIMPLE}
    if notes:
        payload["notes"] = notes
    resp = await client.post("/api/quotations", json=payload, headers=auth_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


async def _accept_quotation(client, auth_headers, qt_id):
    resp = await client.patch(
        f"/api/quotations/{qt_id}/status",
        json={"status": "accepted"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

async def test_create_quotation_returns_201(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": _ITEMS_SIMPLE,
    }, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["status"] == "draft"
    assert data["client_id"] == sample_client_id
    assert len(data["items"]) == 1


async def test_quotation_id_format(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """ID should match PREFIX-QT-YYYY-XXX."""
    data = await _create_quotation(client, auth_headers, sample_client_id)
    import re
    assert re.match(r"^[A-Z0-9]+-QT-\d{4}-\d{3}$", data["id"])


async def test_vat_calculation_single_item(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """qty=5, price=10000 → subtotal=50000, vat=8000, grand=58000."""
    data = await _create_quotation(client, auth_headers, sample_client_id, items=[
        {"description": "Service", "quantity": "5", "unit_price": "10000.00"},
    ])
    assert Decimal(data["subtotal"]) == Decimal("50000.00")
    assert Decimal(data["vat_amount"]) == Decimal("8000.00")
    assert Decimal(data["grand_total"]) == Decimal("58000.00")


async def test_vat_calculation_multi_item(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """Logo(1×15000) + Branding(2×8000) = 31000 subtotal, 4960 vat, 35960 grand."""
    data = await _create_quotation(client, auth_headers, sample_client_id, items=_ITEMS_MULTI)
    assert Decimal(data["subtotal"]) == Decimal("31000.00")
    assert Decimal(data["vat_amount"]) == Decimal("4960.00")
    assert Decimal(data["grand_total"]) == Decimal("35960.00")


async def test_create_quotation_with_notes(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    data = await _create_quotation(client, auth_headers, sample_client_id, notes="30-day payment terms")
    assert data["notes"] == "30-day payment terms"


async def test_create_quotation_invalid_client(client: AsyncClient, auth_headers: dict):
    resp = await client.post("/api/quotations", json={
        "client_id": "00000000-0000-0000-0000-000000000000",
        "items": _ITEMS_SIMPLE,
    }, headers=auth_headers)
    assert resp.status_code == 404


async def test_create_quotation_zero_quantity_rejected(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [{"description": "Bad item", "quantity": "0", "unit_price": "100.00"}],
    }, headers=auth_headers)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def test_list_quotations(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.get("/api/quotations", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["data"]) >= 1
    assert body["meta"]["total"] >= 1


async def test_list_quotations_filter_by_status(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    data = await _create_quotation(client, auth_headers, sample_client_id)
    await client.patch(
        f"/api/quotations/{data['id']}/status",
        json={"status": "pending"},
        headers=auth_headers,
    )
    resp = await client.get("/api/quotations?status=pending", headers=auth_headers)
    assert resp.status_code == 200
    assert all(q["status"] == "pending" for q in resp.json()["data"])


async def test_list_quotations_filter_by_client(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/quotations?client_id={sample_client_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert all(q["client"]["id"] == sample_client_id for q in resp.json()["data"])


# ---------------------------------------------------------------------------
# Get
# ---------------------------------------------------------------------------

async def test_get_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.get(f"/api/quotations/{created['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["id"] == created["id"]


async def test_get_quotation_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/api/quotations/QT-9999-999", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

async def test_update_quotation_replaces_items(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.put(f"/api/quotations/{created['id']}", json={
        "items": [
            {"description": "New service A", "quantity": "3", "unit_price": "5000.00"},
            {"description": "New service B", "quantity": "1", "unit_price": "2000.00"},
        ],
    }, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data["items"]) == 2
    descs = {i["description"] for i in data["items"]}
    assert descs == {"New service A", "New service B"}
    # 3×5000 + 1×2000 = 17000 subtotal, 2720 vat
    assert Decimal(data["subtotal"]) == Decimal("17000.00")
    assert Decimal(data["vat_amount"]) == Decimal("2720.00")


async def test_cannot_update_accepted_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, created["id"])
    resp = await client.put(f"/api/quotations/{created['id']}", json={
        "items": _ITEMS_SIMPLE,
    }, headers=auth_headers)
    assert resp.status_code == 400


async def test_cannot_update_declined_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await client.patch(f"/api/quotations/{created['id']}/status", json={"status": "declined"}, headers=auth_headers)
    resp = await client.put(f"/api/quotations/{created['id']}", json={"notes": "new note"}, headers=auth_headers)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Status updates
# ---------------------------------------------------------------------------

async def test_update_status_to_pending(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.patch(
        f"/api/quotations/{created['id']}/status",
        json={"status": "pending"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "pending"


async def test_update_status_to_accepted(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    data = await _accept_quotation(client, auth_headers, created["id"])
    assert data["status"] == "accepted"


async def test_update_status_to_declined(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.patch(
        f"/api/quotations/{created['id']}/status",
        json={"status": "declined"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "declined"


async def test_invalid_status_rejected(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.patch(
        f"/api/quotations/{created['id']}/status",
        json={"status": "shipped"},  # not a valid status
        headers=auth_headers,
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Convert to invoice
# ---------------------------------------------------------------------------

async def test_convert_accepted_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, created["id"])
    resp = await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["converted_to_invoice"] is True
    assert data["invoice_id"] is not None
    import re
    assert re.match(r"^[A-Z0-9]+-INV-\d{4}-\d{3}$", data["invoice_id"])


async def test_convert_preserves_totals(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """Invoice created from conversion should have same totals as quotation."""
    created = await _create_quotation(client, auth_headers, sample_client_id, items=_ITEMS_MULTI)
    await _accept_quotation(client, auth_headers, created["id"])
    qt_resp = await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    inv_id = qt_resp.json()["data"]["invoice_id"]

    inv_resp = await client.get(f"/api/invoices/{inv_id}", headers=auth_headers)
    assert inv_resp.status_code == 200
    inv = inv_resp.json()["data"]
    assert Decimal(inv["subtotal"]) == Decimal("31000.00")
    assert Decimal(inv["vat_amount"]) == Decimal("4960.00")
    assert Decimal(inv["grand_total"]) == Decimal("35960.00")
    assert inv["payment_status"] == "unpaid"


async def test_cannot_convert_draft_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    assert resp.status_code == 400


async def test_cannot_convert_pending_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await client.patch(f"/api/quotations/{created['id']}/status", json={"status": "pending"}, headers=auth_headers)
    resp = await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    assert resp.status_code == 400


async def test_cannot_convert_twice(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, created["id"])
    await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    resp = await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

async def test_delete_draft_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    resp = await client.delete(f"/api/quotations/{created['id']}", headers=auth_headers)
    assert resp.status_code == 200
    get_resp = await client.get(f"/api/quotations/{created['id']}", headers=auth_headers)
    assert get_resp.status_code == 404


async def test_cannot_delete_converted_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    created = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, created["id"])
    await client.post(f"/api/quotations/{created['id']}/convert", headers=auth_headers)
    resp = await client.delete(f"/api/quotations/{created['id']}", headers=auth_headers)
    assert resp.status_code == 400


async def test_delete_quotation_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.delete("/api/quotations/QT-9999-999", headers=auth_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Auth required
# ---------------------------------------------------------------------------

async def test_requires_auth_list(client: AsyncClient):
    resp = await client.get("/api/quotations")
    assert resp.status_code in (401, 403)


async def test_requires_auth_create(client: AsyncClient, sample_client_id: str):
    resp = await client.post("/api/quotations", json={"client_id": sample_client_id, "items": _ITEMS_SIMPLE})
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Zero-price and discounted line items
# ---------------------------------------------------------------------------

async def test_zero_price_item_accepted(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """unit_price=0 must be valid (complimentary items)."""
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [{"description": "Free bonus item", "quantity": "1", "unit_price": "0"}],
    }, headers=auth_headers)
    assert resp.status_code == 201


async def test_zero_price_item_appears_in_saved_quotation(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """A zero-priced line item must survive the save round-trip."""
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [
            {"description": "Paid service", "quantity": "1", "unit_price": "5000"},
            {"description": "Complimentary install", "quantity": "1", "unit_price": "0"},
        ],
    }, headers=auth_headers)
    assert resp.status_code == 201
    items = resp.json()["data"]["items"]
    assert len(items) == 2
    descs = {i["description"] for i in items}
    assert "Complimentary install" in descs


async def test_negative_price_rejected(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """unit_price below 0 must be rejected with 422."""
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [{"description": "Invalid", "quantity": "1", "unit_price": "-100"}],
    }, headers=auth_headers)
    assert resp.status_code == 422


async def test_discount_applied_to_line_item(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """10% discount on a 10000 item → discount_amount=1000."""
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [{"description": "Camera", "quantity": "1", "unit_price": "10000", "discount_pct": "10"}],
    }, headers=auth_headers)
    assert resp.status_code == 201
    item = resp.json()["data"]["items"][0]
    assert Decimal(item["discount_amount"]) == Decimal("1000.00")


async def test_mixed_zero_and_paid_items_totals(client: AsyncClient, auth_headers: dict, sample_client_id: str):
    """Zero-price item should not inflate or deflate the total."""
    resp = await client.post("/api/quotations", json={
        "client_id": sample_client_id,
        "items": [
            {"description": "Service", "quantity": "2", "unit_price": "5000"},
            {"description": "Free bonus", "quantity": "1", "unit_price": "0"},
        ],
    }, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()["data"]
    # subtotal = 2×5000 + 1×0 = 10000; vat = 1600; grand = 11600
    assert Decimal(data["subtotal"]) == Decimal("10000.00")
    assert Decimal(data["grand_total"]) == Decimal("11600.00")


# ---------------------------------------------------------------------------
# Date filters
#
# These params are part of the published API contract. Before they were wired
# up they were accepted and silently ignored, so a date-filtered request came
# back with everything in it.
# ---------------------------------------------------------------------------

async def test_list_quotations_from_date_keeps_todays_quotation(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timedelta, timezone

    qt = await _create_quotation(client, auth_headers, sample_client_id)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()

    resp = await client.get(f"/api/quotations?from_date={cutoff}", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert qt["id"] in [q["id"] for q in resp.json()["data"]]


async def test_list_quotations_from_date_excludes_earlier_quotations(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timedelta, timezone

    await _create_quotation(client, auth_headers, sample_client_id)
    cutoff = (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()

    resp = await client.get(f"/api/quotations?from_date={cutoff}", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"] == []
    assert resp.json()["meta"]["total"] == 0


async def test_list_quotations_to_date_covers_the_whole_day(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timezone

    qt = await _create_quotation(client, auth_headers, sample_client_id)
    today = datetime.now(timezone.utc).date().isoformat()

    resp = await client.get(f"/api/quotations?to_date={today}", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert qt["id"] in [q["id"] for q in resp.json()["data"]]


async def test_list_quotations_to_date_excludes_later_quotations(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timedelta, timezone

    await _create_quotation(client, auth_headers, sample_client_id)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()

    resp = await client.get(f"/api/quotations?to_date={cutoff}", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"] == []


async def test_list_quotations_date_filter_combines_with_status(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timedelta, timezone

    qt = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, qt["id"])
    await _create_quotation(client, auth_headers, sample_client_id)  # stays draft

    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    resp = await client.get(
        f"/api/quotations?from_date={cutoff}&status=accepted", headers=auth_headers
    )
    assert resp.status_code == 200, resp.text
    assert [q["id"] for q in resp.json()["data"]] == [qt["id"]]


async def test_list_quotations_rejects_a_malformed_date(
    client: AsyncClient, auth_headers: dict
):
    resp = await client.get("/api/quotations?from_date=whenever", headers=auth_headers)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Reopen
# ---------------------------------------------------------------------------

def _iso(delta_days: int) -> str:
    from datetime import datetime, timedelta, timezone

    return (datetime.now(timezone.utc) + timedelta(days=delta_days)).isoformat()


async def _past_expiry_quotation(client, auth_headers, client_id, status="pending"):
    """A quotation whose expiry date has already passed."""
    resp = await client.post(
        "/api/quotations",
        json={
            "client_id": client_id,
            "items": _ITEMS_SIMPLE,
            "status": status,
            "expires_at": _iso(-3),
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


async def _expired_quotation(client, auth_headers, client_id):
    """What the nightly job leaves behind: status 'expired', date in the past."""
    qt = await _past_expiry_quotation(client, auth_headers, client_id)
    resp = await client.patch(
        f"/api/quotations/{qt['id']}/status", json={"status": "expired"}, headers=auth_headers
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


async def test_reopen_expired_sets_pending_with_future_expiry(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime, timedelta, timezone

    qt = await _expired_quotation(client, auth_headers, sample_client_id)

    resp = await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["status"] == "pending"
    assert data["is_expired"] is False
    days_left = (datetime.fromisoformat(data["expires_at"]) - datetime.now(timezone.utc)) / timedelta(days=1)
    assert 29 <= days_left <= 31  # org default validity is 30 days


async def test_reopen_declined_clears_reason(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    resp = await client.post(
        "/api/quotations",
        json={"client_id": sample_client_id, "items": _ITEMS_SIMPLE, "status": "pending"},
        headers=auth_headers,
    )
    qt_id = resp.json()["data"]["id"]
    declined = await client.post(
        f"/api/portal/q/{qt_id}/respond", json={"action": "decline", "decline_reason": "Too expensive"}
    )
    assert declined.status_code == 200, declined.text
    before = await client.get(f"/api/quotations/{qt_id}", headers=auth_headers)
    assert before.json()["data"]["decline_reason"] == "Too expensive"

    resp = await client.post(f"/api/quotations/{qt_id}/reopen", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "pending"
    assert resp.json()["data"]["decline_reason"] is None


async def test_reopen_with_explicit_expiry(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from datetime import datetime

    qt = await _expired_quotation(client, auth_headers, sample_client_id)
    wanted = _iso(5)

    resp = await client.post(
        f"/api/quotations/{qt['id']}/reopen", json={"expires_at": wanted}, headers=auth_headers
    )

    assert resp.status_code == 200, resp.text
    got = datetime.fromisoformat(resp.json()["data"]["expires_at"])
    assert got.date() == datetime.fromisoformat(wanted).date()


async def test_reopen_past_expiry_rejected(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _expired_quotation(client, auth_headers, sample_client_id)

    resp = await client.post(
        f"/api/quotations/{qt['id']}/reopen", json={"expires_at": _iso(-1)}, headers=auth_headers
    )

    assert resp.status_code == 400
    after = await client.get(f"/api/quotations/{qt['id']}", headers=auth_headers)
    assert after.json()["data"]["status"] == "expired"


async def test_reopen_accepted_rejected(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _create_quotation(client, auth_headers, sample_client_id)
    await _accept_quotation(client, auth_headers, qt["id"])

    resp = await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)

    assert resp.status_code == 400
    after = await client.get(f"/api/quotations/{qt['id']}", headers=auth_headers)
    assert after.json()["data"]["status"] == "accepted"


async def test_reopen_pending_not_yet_expired_rejected(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    resp = await client.post(
        "/api/quotations",
        json={"client_id": sample_client_id, "items": _ITEMS_SIMPLE, "status": "pending", "expires_at": _iso(10)},
        headers=auth_headers,
    )
    qt_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/quotations/{qt_id}/reopen", headers=auth_headers)

    assert resp.status_code == 400


async def test_reopen_pending_past_expiry_allowed(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    """Past its date but the nightly job hasn't flipped it yet."""
    qt = await _past_expiry_quotation(client, auth_headers, sample_client_id)
    assert qt["is_expired"] is True

    resp = await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["is_expired"] is False


async def test_reopen_other_org_404(
    client: AsyncClient, auth_headers: dict, other_org_headers: dict, sample_client_id: str
):
    qt = await _expired_quotation(client, auth_headers, sample_client_id)

    resp = await client.post(f"/api/quotations/{qt['id']}/reopen", headers=other_org_headers)

    assert resp.status_code == 404
    # untouched by the other org's attempt, and still reopenable by its owner
    assert (await client.get(f"/api/quotations/{qt['id']}", headers=auth_headers)).json()["data"]["status"] == "expired"
    assert (await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)).status_code == 200


async def test_reopened_quotation_can_be_accepted_and_converted(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _expired_quotation(client, auth_headers, sample_client_id)
    reopened = await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)
    assert reopened.status_code == 200, reopened.text
    await _accept_quotation(client, auth_headers, qt["id"])

    resp = await client.post(f"/api/quotations/{qt['id']}/convert", json={}, headers=auth_headers)

    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["converted_to_invoice"] is True


async def test_reopen_is_audited(
    client: AsyncClient, auth_headers: dict, sample_client_id: str, db_session
):
    from sqlalchemy import select

    from app.models.audit_log import AuditLog

    qt = await _expired_quotation(client, auth_headers, sample_client_id)
    await client.post(f"/api/quotations/{qt['id']}/reopen", headers=auth_headers)

    rows = (await db_session.execute(
        select(AuditLog).where(AuditLog.resource_id == qt["id"], AuditLog.detail.ilike("%reopened%"))
    )).scalars().all()
    assert len(rows) == 1
    assert "expired" in rows[0].detail


# ---------------------------------------------------------------------------
# PDF download
# ---------------------------------------------------------------------------

def _assert_is_pdf(resp, filename: str):
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == f'attachment; filename="{filename}.pdf"'
    assert resp.content.startswith(b"%PDF")


async def test_owner_quotation_pdf_downloads(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _create_quotation(client, auth_headers, sample_client_id)

    resp = await client.get(f"/api/quotations/{qt['id']}/pdf", headers=auth_headers)

    _assert_is_pdf(resp, qt["id"])


async def test_public_quotation_pdf_needs_no_auth(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _create_quotation(client, auth_headers, sample_client_id)

    from app.utils.doc_links import public_pdf_code

    code = public_pdf_code("quotation", qt["id"])
    resp = await client.get(f"/api/portal/q/{qt['id']}/pdf", params={"t": code})  # no auth headers

    _assert_is_pdf(resp, qt["id"])


async def test_public_quotation_pdf_without_code_is_404(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _create_quotation(client, auth_headers, sample_client_id)

    resp = await client.get(f"/api/portal/q/{qt['id']}/pdf")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Quotation not found"


async def test_public_quotation_pdf_with_wrong_or_overlong_code_is_404(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    qt = await _create_quotation(client, auth_headers, sample_client_id)

    for bad in ("wrong", "", "A" * 5000):
        resp = await client.get(f"/api/portal/q/{qt['id']}/pdf", params={"t": bad})
        assert resp.status_code == 404, bad
        assert resp.json()["detail"] == "Quotation not found"


async def test_public_quotation_pdf_rejects_an_invoice_code_and_another_quotations_code(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    from app.utils.doc_links import public_pdf_code

    first = await _create_quotation(client, auth_headers, sample_client_id)
    second = await _create_quotation(client, auth_headers, sample_client_id)

    for code in (public_pdf_code("invoice", first["id"]), public_pdf_code("quotation", second["id"])):
        resp = await client.get(f"/api/portal/q/{first['id']}/pdf", params={"t": code})
        assert resp.status_code == 404


async def test_public_quotation_pdf_unknown_id_404(client: AsyncClient):
    resp = await client.get("/api/portal/q/QT-NOPE-0000/pdf")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Quotation not found"


async def test_quotation_pdf_renders_with_a_line_discount(
    client: AsyncClient, auth_headers: dict, sample_client_id: str
):
    items = [{"description": "Logo", "quantity": "1", "unit_price": "10000.00", "discount_pct": "10"}]
    qt = await _create_quotation(client, auth_headers, sample_client_id, items=items)

    resp = await client.get(f"/api/quotations/{qt['id']}/pdf", headers=auth_headers)

    _assert_is_pdf(resp, qt["id"])


async def test_public_quotation_pdf_is_rate_limited(client: AsyncClient, monkeypatch):
    """Rendering a PDF is expensive and this route needs no login."""
    from app.utils.rate_limit import limiter

    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    try:
        codes = [(await client.get("/api/portal/q/QT-NOPE-0000/pdf")).status_code for _ in range(25)]
    finally:
        limiter.reset()

    assert codes[0] == 404
    assert 429 in codes
