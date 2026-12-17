from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.db.session import SessionLocal
from app.main import app
from app.models.crm import CrmSettings, Enquiry, PipelineAccount, PipelineCall
from app.utils.dates import workshop_today
from tests.owner_session import ensure_owner_session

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
    ensure_owner_session(client)


def _account_count() -> int:
    db = SessionLocal()
    try:
        return int(db.scalar(select(func.count()).select_from(PipelineAccount)) or 0)
    finally:
        db.close()


def _call_count() -> int:
    db = SessionLocal()
    try:
        return int(db.scalar(select(func.count()).select_from(PipelineCall)) or 0)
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


def _call_body(**overrides: object) -> dict:
    payload = {
        "outcome": "interested",
        "stage": "contacted",
        "follow_up": "in_a_week",
        "note": "wants fleet price for 20 tyres",
    }
    payload.update(overrides)
    return payload


def _insert_call(account_id: int, call_date: object, outcome: str = "interested") -> None:
    db = SessionLocal()
    try:
        db.add(
            PipelineCall(
                pipeline_account_id=account_id,
                call_date=call_date,
                outcome=outcome,
                note=None,
            )
        )
        db.commit()
    finally:
        db.close()


def test_ordinary_outcomes_keep_the_submitted_stage_and_offset() -> None:
    today = workshop_today()
    outcomes = (
        "interested",
        "call_back",
        "quote_sent",
        "visit_booked",
        "order_placed",
        "not_now",
        "no_answer",
    )
    for outcome in outcomes:
        created = _create(business_name=outcome, mobile=None)
        saved = client.post(
            f"/api/v1/pipeline/accounts/{created['id']}/calls",
            json=_call_body(outcome=outcome, stage="quote", follow_up="in_3_days", note="   "),
        )
        assert saved.status_code == 201, saved.json()
        body = saved.json()
        assert body["stage"] == "quote"
        assert body["next_follow_up"] == (today + timedelta(days=3)).isoformat()
        assert body["call_count"] == 1
        assert body["calls"][0]["outcome"] == outcome
        assert body["calls"][0]["call_date"] == today.isoformat()
        assert body["calls"][0]["note"] is None
        assert body["last_call"] == body["calls"][0]


def test_won_forces_won_and_lost_clears_the_follow_up() -> None:
    today = workshop_today()
    won = _create(business_name="Won fleet", mobile="9847011111")
    won_saved = client.post(
        f"/api/v1/pipeline/accounts/{won['id']}/calls",
        json=_call_body(outcome="won", stage="lead", follow_up="tomorrow"),
    )
    assert won_saved.status_code == 201
    assert won_saved.json()["stage"] == "won"
    assert won_saved.json()["next_follow_up"] == (today + timedelta(days=1)).isoformat()

    won_without_date = _create(business_name="Won later", mobile="9847012222")
    cleared = client.post(
        f"/api/v1/pipeline/accounts/{won_without_date['id']}/calls",
        json=_call_body(outcome="won", stage="quote", follow_up="no_follow_up"),
    )
    assert cleared.status_code == 201
    assert cleared.json()["stage"] == "won"
    assert cleared.json()["next_follow_up"] is None

    lost = _create(business_name="Lost fleet", mobile="9847013333")
    lost_saved = client.post(
        f"/api/v1/pipeline/accounts/{lost['id']}/calls",
        json=_call_body(outcome="lost", stage="contacted", follow_up="in_a_week", note="not now"),
    )
    assert lost_saved.status_code == 201
    lost_body = lost_saved.json()
    assert lost_body["stage"] == "lost"
    assert lost_body["next_follow_up"] is None
    assert lost_body["calls"][0]["outcome"] == "lost"
    assert lost_body["calls"][0]["note"] == "not now"

    ordinary_lost = _create(business_name="Interested but lost", mobile="9847014444")
    ordinary = client.post(
        f"/api/v1/pipeline/accounts/{ordinary_lost['id']}/calls",
        json=_call_body(outcome="interested", stage="lost", follow_up="in_a_week"),
    )
    assert ordinary.status_code == 201
    assert ordinary.json()["stage"] == "lost"
    assert ordinary.json()["next_follow_up"] is None
    assert ordinary.json()["calls"][0]["outcome"] == "interested"


def test_invalid_call_inserts_nothing() -> None:
    created = _create()
    cases = [
        _call_body(outcome="called"),
        _call_body(stage="visit"),
        _call_body(follow_up="next_week"),
        _call_body(note="x" * 501),
        {},
    ]
    for payload in cases:
        response = client.post(f"/api/v1/pipeline/accounts/{created['id']}/calls", json=payload)
        assert response.status_code == 422
        assert response.json()["detail"] == "Choose a valid value."
    assert _call_count() == 0
    item = client.get("/api/v1/pipeline").json()["items"][0]
    assert item["stage"] == "lead"
    assert item["call_count"] == 0
    assert item["next_follow_up"] == workshop_today().isoformat()


def test_unknown_account_call_is_not_found() -> None:
    response = client.post("/api/v1/pipeline/accounts/999999/calls", json=_call_body())
    assert response.status_code == 404
    assert response.json()["detail"] == "That business is not in the pipeline."
    assert _call_count() == 0


def test_calls_append_and_weekly_counts_update_immediately() -> None:
    today = workshop_today()
    first_account = _create(business_name="First fleet", mobile="9847021111")
    second_account = _create(business_name="Second fleet", mobile="9847022222")
    enquiries_before = _enquiry_count()
    first = client.post(
        f"/api/v1/pipeline/accounts/{first_account['id']}/calls",
        json=_call_body(outcome="interested", stage="contacted", follow_up="in_a_week"),
    )
    assert first.status_code == 201
    assert first.json()["call_count"] == 1
    assert first.json()["next_follow_up"] == (today + timedelta(days=7)).isoformat()
    second = client.post(
        f"/api/v1/pipeline/accounts/{first_account['id']}/calls",
        json=_call_body(outcome="call_back", stage="quote", follow_up="tomorrow", note=None),
    )
    assert second.status_code == 201
    body = second.json()
    assert body["call_count"] == 2
    assert [call["outcome"] for call in body["calls"]] == ["interested", "call_back"]
    assert body["calls"][0]["id"] < body["calls"][1]["id"]
    assert body["last_call"]["id"] == body["calls"][1]["id"]
    assert body["stage"] == "quote"
    assert body["next_follow_up"] == (today + timedelta(days=1)).isoformat()
    assert _enquiry_count() == enquiries_before

    listed = client.get("/api/v1/pipeline")
    summary = listed.json()["summary"]
    assert summary["calls_this_week"] == 2
    assert summary["calls_last_week"] == 0
    assert summary["target_met"] is False
    assert summary["shortfall"] == 18
    assert summary["weeks"][-1]["calls"] == 2
    assert summary["weeks"][-1]["end"] == today.isoformat()

    searched = client.get("/api/v1/pipeline", params={"q": "second"})
    assert [item["id"] for item in searched.json()["items"]] == [second_account["id"]]
    assert searched.json()["summary"]["calls_this_week"] == 2

    patched = client.patch("/api/v1/pipeline/settings", json={"weekly_call_target": 2})
    assert patched.status_code == 200
    updated = client.get("/api/v1/pipeline").json()["summary"]
    assert updated["calls_this_week"] == 2
    assert updated["target_met"] is True
    assert updated["shortfall"] == 0


def test_week_windows_are_consecutive_and_use_kolkata_dates() -> None:
    today = workshop_today()
    kolkata = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    utc_today = datetime.now(UTC).date()
    created = _create()
    saved = client.post(f"/api/v1/pipeline/accounts/{created['id']}/calls", json=_call_body())
    assert saved.status_code == 201
    assert saved.json()["calls"][0]["call_date"] == today.isoformat()
    assert today == kolkata
    if utc_today != kolkata:
        assert saved.json()["calls"][0]["call_date"] != utc_today.isoformat()

    for days_ago in (6, 7, 13, 14, 55, 56):
        _insert_call(created["id"], today - timedelta(days=days_ago))

    summary = client.get("/api/v1/pipeline").json()["summary"]
    weeks = summary["weeks"]
    assert len(weeks) == 8
    previous_end = None
    for window in weeks:
        start = datetime.strptime(window["start"], "%Y-%m-%d").date()
        end = datetime.strptime(window["end"], "%Y-%m-%d").date()
        assert (end - start).days == 6
        if previous_end is not None:
            assert start == previous_end + timedelta(days=1)
        previous_end = end
    assert weeks[0]["start"] == (today - timedelta(days=55)).isoformat()
    assert weeks[0]["end"] == (today - timedelta(days=49)).isoformat()
    assert weeks[-2]["start"] == (today - timedelta(days=13)).isoformat()
    assert weeks[-2]["end"] == (today - timedelta(days=7)).isoformat()
    assert weeks[-1]["start"] == (today - timedelta(days=6)).isoformat()
    assert weeks[-1]["end"] == today.isoformat()
    assert summary["calls_this_week"] == 2
    assert summary["calls_last_week"] == 2
    assert weeks[-1]["calls"] == 2
    assert weeks[-2]["calls"] == 2
    assert weeks[-3]["calls"] == 1
    assert weeks[0]["calls"] == 1
    assert sum(window["calls"] for window in weeks) == 6


def test_call_on_a_lost_account_can_move_it_back() -> None:
    today = workshop_today()
    created = _create()
    closed = client.post(
        f"/api/v1/pipeline/accounts/{created['id']}/calls",
        json=_call_body(outcome="lost", stage="contacted", follow_up="in_a_week"),
    )
    assert closed.status_code == 201
    reopened = client.post(
        f"/api/v1/pipeline/accounts/{created['id']}/calls",
        json=_call_body(outcome="interested", stage="lead", follow_up="in_a_week"),
    )
    assert reopened.status_code == 201
    body = reopened.json()
    assert body["stage"] == "lead"
    assert body["next_follow_up"] == (today + timedelta(days=7)).isoformat()
    assert body["call_count"] == 2
    assert [call["outcome"] for call in body["calls"]] == ["lost", "interested"]


def test_stuck_stage_uses_overdue_open_accounts_after_a_call() -> None:
    today = workshop_today()
    due = _create(business_name="Due lead", tyres_per_year=40, mobile="9847031111")
    overdue_lead = _create(business_name="Overdue lead", tyres_per_year=10, mobile="9847032222")
    overdue_quote = _create(business_name="Overdue quote", tyres_per_year=25, mobile="9847033333")
    _set_account(overdue_lead["id"], next_follow_up=today - timedelta(days=1))
    client.post(
        f"/api/v1/pipeline/accounts/{overdue_quote['id']}/calls",
        json=_call_body(outcome="quote_sent", stage="quote", follow_up="no_follow_up"),
    )
    _set_account(overdue_quote["id"], next_follow_up=today - timedelta(days=2))
    summary = client.get("/api/v1/pipeline").json()["summary"]
    assert summary["stuck_stage"] == "lead"
    assert summary["stuck_count"] == 1
    assert summary["largest_open_account_id"] == due["id"]
    assert summary["calls_this_week"] == 1


def test_cross_site_call_is_refused() -> None:
    created = _create()
    response = client.post(
        f"/api/v1/pipeline/accounts/{created['id']}/calls",
        json=_call_body(),
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-site requests are not allowed."
    assert _call_count() == 0
    assert client.get("/api/v1/pipeline").json()["items"][0]["call_count"] == 0
