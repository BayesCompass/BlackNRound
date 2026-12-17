from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.db.session import SessionLocal
from app.main import app
from app.models.crm import CrmSettings, Enquiry, EnquiryCall
from app.utils.dates import workshop_today
from tests.owner_session import ensure_owner_session

client = TestClient(app)


def setup_function() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(EnquiryCall))
        db.execute(delete(Enquiry))
        db.commit()
    finally:
        db.close()
    ensure_owner_session(client)


def _count() -> int:
    db = SessionLocal()
    try:
        return int(db.scalar(select(func.count()).select_from(Enquiry)) or 0)
    finally:
        db.close()


def _body(**overrides: object) -> dict:
    payload = {
        "customer_name": "Meera Nair",
        "mobile": "9847012345",
        "source": "phone_call",
        "requirement": "4 tyres, 205/55 R16",
    }
    payload.update(overrides)
    return payload


def _create(**overrides: object) -> dict:
    response = client.post("/api/v1/enquiries", json=_body(**overrides))
    assert response.status_code == 201, response.json()
    return response.json()


def test_create_enquiry_is_open_and_not_called() -> None:
    body = _create()
    assert body["status"] == "open"
    assert body["called"] is False
    assert body["lost_reason"] is None
    assert body["next_follow_up"] is None
    assert body["calls"] == []
    assert body["customer_name"] == "Meera Nair"
    assert body["mobile"] == "9847012345"


def test_blank_name_short_mobile_bad_prefix_and_future_date_insert_nothing() -> None:
    today = workshop_today()
    cases = [
        _body(customer_name="   "),
        _body(mobile="98470123"),
        _body(mobile="1234567890"),
        _body(enquiry_date=(today + timedelta(days=1)).isoformat()),
    ]
    messages = [
        "Enter a name.",
        "Enter a 10-digit mobile number.",
        "Enter a 10-digit mobile number.",
        "Enquiry date cannot be in the future.",
    ]
    for payload, message in zip(cases, messages, strict=True):
        response = client.post("/api/v1/enquiries", json=payload)
        assert response.status_code == 422
        assert response.json()["detail"] == message
    assert _count() == 0


def test_mobile_spaces_are_stored_as_ten_digits_and_duplicates_are_kept() -> None:
    first = _create(mobile="98470 12345")
    second = _create(mobile="9847012345", customer_name="Another person")
    assert first["mobile"] == "9847012345"
    assert second["mobile"] == "9847012345"
    assert first["id"] != second["id"]
    assert _count() == 2


def test_list_defaults_to_this_month_and_summary_ignores_row_filters() -> None:
    today = workshop_today()
    last_month = today.replace(day=1) - timedelta(days=1)
    older = today - timedelta(days=8)
    current = _create()
    _create(customer_name="Older month", mobile="9847011111", enquiry_date=last_month.isoformat())
    _create(customer_name="Eight days ago", mobile="9847022222", enquiry_date=older.isoformat(), source="instagram")
    called = _create(customer_name="Already called", mobile="9847033333", requirement="alignment")
    client.post(f"/api/v1/enquiries/{called['id']}/mark-called")

    listed = client.get("/api/v1/enquiries")
    assert listed.status_code == 200
    body = listed.json()
    assert body["period_label"] == "This month"
    assert body["date_from"] == today.replace(day=1).isoformat()
    assert body["date_to"] == today.isoformat()
    ids = {item["id"] for item in body["items"]}
    assert current["id"] in ids
    assert called["id"] in ids
    assert all(item["enquiry_date"] >= body["date_from"] for item in body["items"])

    widened = client.get(
        "/api/v1/enquiries",
        params={"date_from": last_month.isoformat(), "date_to": today.isoformat()},
    )
    assert widened.status_code == 200
    widened_ids = {item["id"] for item in widened.json()["items"]}
    assert current["id"] in widened_ids
    assert len(widened_ids) == 4
    assert widened.json()["period_label"] == f"{last_month.isoformat()} to {today.isoformat()}"

    filtered = client.get("/api/v1/enquiries", params={"called": "not", "q": "alignment"})
    assert filtered.status_code == 200
    filtered_body = filtered.json()
    assert filtered_body["items"] == []
    assert filtered_body["summary"]["enquiry_count"] == body["summary"]["enquiry_count"]
    assert filtered_body["summary"]["called_count"] == 1
    assert [row["source"] for row in filtered_body["summary"]["by_source"]] == [
        "walk_in_no_purchase",
        "phone_call",
        "instagram",
        "customer_referral",
    ]
    assert filtered_body["summary"]["last_seven_days"]["enquiry_count"] == 2
    assert filtered_body["summary"]["last_seven_days"]["called_count"] == 1


def test_called_percent_rounds_half_up() -> None:
    first = _create(mobile="9847044441")
    _create(mobile="9847044442")
    _create(mobile="9847044443")
    client.post(f"/api/v1/enquiries/{first['id']}/mark-called")
    one = client.get("/api/v1/enquiries").json()["summary"]["called_percent"]
    assert one == 33
    second = _create(mobile="9847044444")
    client.post(f"/api/v1/enquiries/{second['id']}/mark-called")
    # Four enquiries, two called: still 50. Mark the remaining two-of-three case on a fresh set.
    setup_function()
    created = [_create(mobile=f"984705555{index}") for index in range(3)]
    client.post(f"/api/v1/enquiries/{created[0]['id']}/mark-called")
    client.post(f"/api/v1/enquiries/{created[1]['id']}/mark-called")
    assert client.get("/api/v1/enquiries").json()["summary"]["called_percent"] == 67


def test_mark_called_is_idempotent_and_updates_timestamp() -> None:
    created = _create()
    db = SessionLocal()
    try:
        enquiry = db.get(Enquiry, created["id"])
        assert enquiry is not None
        enquiry.updated_at = datetime.now(UTC) - timedelta(days=2)
        previous = enquiry.updated_at
        db.commit()
    finally:
        db.close()

    marked = client.post(f"/api/v1/enquiries/{created['id']}/mark-called")
    assert marked.status_code == 200
    body = marked.json()
    assert body["called"] is True
    assert body["status"] == "open"
    assert len(body["calls"]) == 1
    assert body["calls"][0]["outcome"] == "called"
    assert body["calls"][0]["note"] is None
    assert body["first_call_date"] == workshop_today().isoformat()

    db = SessionLocal()
    try:
        enquiry = db.get(Enquiry, created["id"])
        assert enquiry is not None
        assert enquiry.updated_at > previous
        enquiry.updated_at = previous
        db.commit()
    finally:
        db.close()

    again = client.post(f"/api/v1/enquiries/{created['id']}/mark-called")
    assert again.status_code == 200
    assert len(again.json()["calls"]) == 1
    db = SessionLocal()
    try:
        enquiry = db.get(Enquiry, created["id"])
        assert enquiry is not None
        assert enquiry.updated_at == previous
    finally:
        db.close()


def test_follow_up_sets_next_date_and_not_buying_closes_the_enquiry() -> None:
    created = _create()
    saved = client.post(
        f"/api/v1/enquiries/{created['id']}/calls",
        json={"outcome": "will_come_in", "follow_up": "in_3_days", "note": "Coming Saturday"},
    )
    assert saved.status_code == 201
    body = saved.json()
    assert body["status"] == "open"
    assert body["next_follow_up"] == (workshop_today() + timedelta(days=3)).isoformat()
    assert body["calls"][0]["outcome"] == "will_come_in"
    assert body["calls"][0]["note"] == "Coming Saturday"
    assert body["calls"][0]["next_follow_up"] == body["next_follow_up"]

    missing_reason = client.post(
        f"/api/v1/enquiries/{created['id']}/calls",
        json={"outcome": "not_buying", "follow_up": "no_follow_up"},
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["detail"] == "Choose why they are not buying."
    assert len(client.get("/api/v1/enquiries").json()["items"][0]["calls"]) == 1

    closed = client.post(
        f"/api/v1/enquiries/{created['id']}/calls",
        json={"outcome": "not_buying", "follow_up": "in_a_week", "lost_reason": "price_too_high"},
    )
    assert closed.status_code == 201
    closed_body = closed.json()
    assert closed_body["status"] == "lost"
    assert closed_body["lost_reason"] == "price_too_high"
    assert closed_body["next_follow_up"] is None
    assert closed_body["calls"][-1]["lost_reason"] == "price_too_high"
    assert closed_body["calls"][-1]["next_follow_up"] is None

    further = client.post(
        f"/api/v1/enquiries/{created['id']}/calls",
        json={"outcome": "call_again_later", "follow_up": "tomorrow"},
    )
    assert further.status_code == 409
    assert further.json()["detail"] == "This enquiry is already closed."
    marked = client.post(f"/api/v1/enquiries/{created['id']}/mark-called")
    assert marked.status_code == 409
    assert marked.json()["detail"] == "This enquiry is already closed."


def test_unknown_enquiry_is_not_found() -> None:
    missing = client.post("/api/v1/enquiries/999999/mark-called")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "That enquiry is not in the list."
    follow = client.post(
        "/api/v1/enquiries/999999/calls",
        json={"outcome": "no_answer", "follow_up": "tomorrow"},
    )
    assert follow.status_code == 404
    assert follow.json()["detail"] == "That enquiry is not in the list."


def test_cross_site_create_is_refused() -> None:
    response = client.post(
        "/api/v1/enquiries",
        json=_body(),
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-site requests are not allowed."
    assert _count() == 0


def test_enquiry_writes_do_not_touch_crm_settings() -> None:
    db = SessionLocal()
    try:
        before = db.scalar(select(CrmSettings)).updated_at
    finally:
        db.close()
    _create()
    db = SessionLocal()
    try:
        after = db.scalar(select(CrmSettings)).updated_at
        assert after == before
        assert db.scalar(select(func.count()).select_from(Enquiry)) == 1
    finally:
        db.close()


def test_start_date_after_end_date_is_rejected() -> None:
    today = workshop_today()
    response = client.get(
        "/api/v1/enquiries",
        params={"date_from": today.isoformat(), "date_to": (today - timedelta(days=1)).isoformat()},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "The start date is after the end date."
