from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.db.session import SessionLocal
from app.main import app
from app.models.crm import CrmSettings, Enquiry, PipelineAccount, PipelineCall
from app.utils.dates import workshop_today

client = TestClient(app)


def setup_function() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(PipelineCall))
        db.execute(delete(PipelineAccount))
        settings = db.scalar(select(CrmSettings))
        if settings is not None and settings.weekly_call_target != 20:
            settings.weekly_call_target = 20
        db.commit()
    finally:
        db.close()


def _account_count() -> int:
    db = SessionLocal()
    try:
        return int(db.scalar(select(func.count()).select_from(PipelineAccount)) or 0)
    finally:
        db.close()


def _enquiry_count() -> int:
    db = SessionLocal()
    try:
        return int(db.scalar(select(func.count()).select_from(Enquiry)) or 0)
    finally:
        db.close()


def _body(**overrides: object) -> dict:
    payload = {
        "business_name": "Cochin Fleet",
        "business_type": "taxi_operator",
        "contact_name": "Ravi",
        "mobile": "9847012345",
        "vehicle_count": 12,
        "tyres_per_year": 40,
        "current_supplier": "Local dealer",
    }
    payload.update(overrides)
    return payload


def _create(**overrides: object) -> dict:
    response = client.post("/api/v1/pipeline/accounts", json=_body(**overrides))
    assert response.status_code == 201, response.json()
    return response.json()


def _weeks(today) -> list[dict]:
    windows = []
    for index in range(8):
        end = today - timedelta(days=(7 - index) * 7)
        start = end - timedelta(days=6)
        windows.append({"start": start.isoformat(), "end": end.isoformat(), "calls": 0})
    return windows


def _set_account(account_id: int, **fields: object) -> None:
    db = SessionLocal()
    try:
        account = db.get(PipelineAccount, account_id)
        assert account is not None
        for key, value in fields.items():
            setattr(account, key, value)
        db.commit()
    finally:
        db.close()


def _updated_at(account_id: int) -> datetime:
    db = SessionLocal()
    try:
        account = db.get(PipelineAccount, account_id)
        assert account is not None
        return account.updated_at
    finally:
        db.close()


def _settings_updated_at() -> datetime:
    db = SessionLocal()
    try:
        settings = db.scalar(select(CrmSettings))
        assert settings is not None
        return settings.updated_at
    finally:
        db.close()


def test_first_get_returns_target_eight_empty_weeks_and_no_items() -> None:
    today = workshop_today()
    response = client.get("/api/v1/pipeline")
    assert response.status_code == 200
    body = response.json()
    assert body["weekly_call_target"] == 20
    assert body["items"] == []
    summary = body["summary"]
    assert summary["calls_this_week"] == 0
    assert summary["calls_last_week"] == 0
    assert summary["target_met"] is False
    assert summary["shortfall"] == 20
    assert summary["due_today"] == 0
    assert summary["overdue"] == 0
    assert summary["open_tyres_per_year"] == 0
    assert summary["open_account_count"] == 0
    assert summary["won_account_count"] == 0
    assert summary["stuck_stage"] is None
    assert summary["stuck_count"] == 0
    assert summary["largest_open_account_id"] is None
    assert summary["weeks"] == _weeks(today)
    assert set(summary) == {
        "calls_this_week",
        "calls_last_week",
        "target_met",
        "shortfall",
        "due_today",
        "overdue",
        "open_tyres_per_year",
        "open_account_count",
        "won_account_count",
        "stuck_stage",
        "stuck_count",
        "largest_open_account_id",
        "weeks",
    }


def test_create_requires_name_and_type_and_applies_defaults() -> None:
    enquiries_before = _enquiry_count()
    missing_type = client.post("/api/v1/pipeline/accounts", json={"business_name": "Harbour Cabs"})
    assert missing_type.status_code == 422
    assert missing_type.json()["detail"] == "Choose a valid value."
    missing_name = client.post("/api/v1/pipeline/accounts", json={"business_type": "fleet"})
    assert missing_name.status_code == 422
    assert missing_name.json()["detail"] == "Enter the business name."
    blank_name = client.post("/api/v1/pipeline/accounts", json=_body(business_name="   "))
    assert blank_name.status_code == 422
    assert blank_name.json()["detail"] == "Enter the business name."
    assert _account_count() == 0

    created = _create(
        business_name="  Harbour Cabs  ",
        contact_name="   ",
        mobile="",
        vehicle_count=None,
        tyres_per_year=None,
        current_supplier="  ",
    )
    assert created["business_name"] == "Harbour Cabs"
    assert created["business_type"] == "taxi_operator"
    assert created["contact_name"] is None
    assert created["mobile"] is None
    assert created["vehicle_count"] == 0
    assert created["tyres_per_year"] == 0
    assert created["current_supplier"] == "Not known"
    assert created["stage"] == "lead"
    assert created["next_follow_up"] == workshop_today().isoformat()
    assert created["call_count"] == 0
    assert created["last_call"] is None
    assert created["calls"] == []
    assert _enquiry_count() == enquiries_before
    assert _updated_at(created["id"]) is not None


def test_invalid_account_data_inserts_nothing() -> None:
    cases = [
        (_body(mobile="98470123"), "Enter a 10-digit mobile number, or leave the phone blank."),
        (_body(mobile="1234567890"), "Enter a 10-digit mobile number, or leave the phone blank."),
        (_body(mobile="09847012345"), "Enter a 10-digit mobile number, or leave the phone blank."),
        (_body(business_type="walk_in"), "Choose a valid value."),
        (_body(vehicle_count=-1), "Enter a vehicle count from 0 to 100000."),
        (_body(vehicle_count=100001), "Enter a vehicle count from 0 to 100000."),
        (_body(tyres_per_year=-1), "Enter tyres a year from 0 to 1000000."),
        (_body(tyres_per_year=1000001), "Enter tyres a year from 0 to 1000000."),
    ]
    for payload, message in cases:
        response = client.post("/api/v1/pipeline/accounts", json=payload)
        assert response.status_code == 422
        assert response.json()["detail"] == message
    assert _account_count() == 0


def test_blank_mobile_is_null_and_duplicate_mobiles_are_kept() -> None:
    spaced = _create(mobile="98470 12345", business_name="First")
    blank = _create(mobile="   ", business_name="Second", contact_name=None)
    duplicate = _create(mobile="9847012345", business_name="Third")
    assert spaced["mobile"] == "9847012345"
    assert blank["mobile"] is None
    assert duplicate["mobile"] == "9847012345"
    assert len({spaced["id"], blank["id"], duplicate["id"]}) == 3


def test_stage_moves_follow_up_and_updated_at() -> None:
    created = _create()
    past = datetime(2020, 1, 1, tzinfo=UTC)
    _set_account(created["id"], updated_at=past)
    same = client.patch(
        f"/api/v1/pipeline/accounts/{created['id']}",
        json={"business_name": "Cochin Fleet"},
    )
    assert same.status_code == 200
    assert same.json()["next_follow_up"] == workshop_today().isoformat()
    assert _updated_at(created["id"]) == past

    lost = client.patch(f"/api/v1/pipeline/accounts/{created['id']}", json={"stage": "lost"})
    assert lost.status_code == 200
    assert lost.json()["stage"] == "lost"
    assert lost.json()["next_follow_up"] is None
    assert _updated_at(created["id"]) > past

    _set_account(created["id"], updated_at=past)
    again = client.patch(f"/api/v1/pipeline/accounts/{created['id']}", json={"stage": "lost"})
    assert again.status_code == 200
    assert again.json()["next_follow_up"] is None
    assert _updated_at(created["id"]) == past

    restored = client.patch(f"/api/v1/pipeline/accounts/{created['id']}", json={"stage": "lead"})
    assert restored.status_code == 200
    assert restored.json()["stage"] == "lead"
    assert restored.json()["next_follow_up"] == (workshop_today() + timedelta(days=7)).isoformat()
    assert _updated_at(created["id"]) > past

    moved = client.patch(f"/api/v1/pipeline/accounts/{created['id']}", json={"stage": "contacted"})
    assert moved.status_code == 200
    assert moved.json()["stage"] == "contacted"
    assert moved.json()["next_follow_up"] == restored.json()["next_follow_up"]

    rejected = client.patch(f"/api/v1/pipeline/accounts/{created['id']}", json={"stage": "visit"})
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == "Choose a valid value."
    assert client.get("/api/v1/pipeline").json()["items"][0]["stage"] == "contacted"


def test_weekly_target_rejects_zero_and_persists_a_valid_change() -> None:
    past = datetime(2020, 1, 1, tzinfo=UTC)
    db = SessionLocal()
    try:
        settings = db.scalar(select(CrmSettings))
        assert settings is not None
        settings.updated_at = past
        db.commit()
    finally:
        db.close()

    rejected = client.patch("/api/v1/pipeline/settings", json={"weekly_call_target": 0})
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == "Weekly call target must be at least 1."
    listed = client.get("/api/v1/pipeline")
    assert listed.json()["weekly_call_target"] == 20
    assert _settings_updated_at() == past

    saved = client.patch("/api/v1/pipeline/settings", json={"weekly_call_target": 15})
    assert saved.status_code == 200
    assert saved.json() == {"weekly_call_target": 15}
    assert client.get("/api/v1/pipeline").json()["weekly_call_target"] == 15
    assert client.get("/api/v1/pipeline").json()["summary"]["shortfall"] == 15
    assert _settings_updated_at() > past

    unchanged = _settings_updated_at()
    repeat = client.patch("/api/v1/pipeline/settings", json={"weekly_call_target": 15})
    assert repeat.status_code == 200
    assert repeat.json()["weekly_call_target"] == 15
    assert _settings_updated_at() == unchanged


def test_summary_counts_due_overdue_open_tyres_and_ignores_search() -> None:
    today = workshop_today()
    due = _create(business_name="Due Today", tyres_per_year=40, mobile="9847011111")
    overdue = _create(business_name="Overdue Lead", tyres_per_year=10, mobile="9847022222", contact_name="Anita")
    won = _create(business_name="Won Fleet", tyres_per_year=100, mobile="9847033333")
    lost = _create(business_name="Lost Fleet", tyres_per_year=8, mobile="9847044444")
    quote = _create(business_name="Overdue Quote", business_type="fleet", tyres_per_year=25, mobile="9847055555")
    _set_account(overdue["id"], next_follow_up=today - timedelta(days=1))
    _set_account(won["id"], stage="won", next_follow_up=today - timedelta(days=1))
    client.patch(f"/api/v1/pipeline/accounts/{lost['id']}", json={"stage": "lost"})
    client.patch(f"/api/v1/pipeline/accounts/{quote['id']}", json={"stage": "quote"})
    _set_account(quote["id"], next_follow_up=today - timedelta(days=2))

    listed = client.get("/api/v1/pipeline")
    summary = listed.json()["summary"]
    assert summary["due_today"] == 1
    assert summary["overdue"] == 3
    assert summary["open_tyres_per_year"] == 75
    assert summary["open_account_count"] == 3
    assert summary["won_account_count"] == 1
    assert summary["stuck_stage"] == "lead"
    assert summary["stuck_count"] == 1
    assert summary["largest_open_account_id"] == due["id"]
    assert summary["calls_this_week"] == 0
    assert summary["weeks"] == _weeks(today)

    searched = client.get("/api/v1/pipeline", params={"q": "anita"})
    assert searched.status_code == 200
    assert [item["id"] for item in searched.json()["items"]] == [overdue["id"]]
    assert searched.json()["summary"] == summary

    by_mobile = client.get("/api/v1/pipeline", params={"q": "9847011111"})
    assert [item["id"] for item in by_mobile.json()["items"]] == [due["id"]]
    assert by_mobile.json()["summary"]["open_account_count"] == 3


def test_unknown_account_is_not_found() -> None:
    response = client.patch("/api/v1/pipeline/accounts/999999", json={"stage": "quote"})
    assert response.status_code == 404
    assert response.json()["detail"] == "That business is not in the pipeline."


def test_cross_site_patch_is_refused() -> None:
    created = _create()
    response = client.patch(
        f"/api/v1/pipeline/accounts/{created['id']}",
        json={"stage": "quote"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-site requests are not allowed."
    assert client.get("/api/v1/pipeline").json()["items"][0]["stage"] == "lead"

    settings = client.patch(
        "/api/v1/pipeline/settings",
        json={"weekly_call_target": 8},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert settings.status_code == 403
    assert client.get("/api/v1/pipeline").json()["weekly_call_target"] == 20


def test_missing_settings_row_is_reported() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(CrmSettings))
        db.commit()
    finally:
        db.close()
    try:
        response = client.get("/api/v1/pipeline")
        assert response.status_code == 503
        assert response.json()["detail"] == "CRM settings are not in the database. Apply migrations and try again."
    finally:
        db = SessionLocal()
        try:
            db.add(CrmSettings(singleton_key=True, weekly_call_target=20))
            db.commit()
        finally:
            db.close()
