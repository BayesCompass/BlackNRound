from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.main import app
from app.models.access import Location
from app.models.setup import DealerSetup, OnboardingStep, RecurringExpense
from app.setup_defaults import DEFAULT_EXPENSES, DEFAULT_STEPS
from tests.owner_session import ensure_owner_session, release_workshop_people

client = TestClient(app)


def _reseed() -> None:
    db = SessionLocal()
    try:
        release_workshop_people(db)
        db.execute(delete(RecurringExpense))
        db.execute(delete(OnboardingStep))
        db.execute(delete(DealerSetup))
        db.flush()
        setup = DealerSetup(status="in_progress", singleton_key=True)
        db.add(setup)
        db.flush()
        for step in DEFAULT_STEPS:
            db.add(
                OnboardingStep(
                    dealer_setup_id=setup.id,
                    step_key=step["step_key"],
                    title=step["title"],
                    description=step["description"],
                    position=step["position"],
                    status="pending",
                )
            )
        for expense in DEFAULT_EXPENSES:
            db.add(
                RecurringExpense(
                    dealer_setup_id=setup.id,
                    code=expense["code"],
                    name=expense["name"],
                    amount=None,
                    due_day=expense["due_day"],
                    payment_method=expense["payment_method"],
                    currency_code="INR",
                    is_optional=expense["is_optional"],
                    is_system=True,
                    is_active=True,
                    sort_order=expense["sort_order"],
                )
            )
        db.add(
            Location(
                dealer_setup_id=setup.id,
                code="SHOP",
                name="Shop",
                location_type="store",
                is_main=True,
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()


def setup_function() -> None:
    _reseed()
    ensure_owner_session(client)


def _expense(snapshot: dict, code: str) -> dict:
    return next(expense for expense in snapshot["expenses"] if expense["code"] == code)


def _body(expense: dict, **overrides) -> dict:
    payload = {
        "name": expense["name"],
        "amount": expense["amount"],
        "due_day": expense["due_day"],
        "payment_method": expense["payment_method"],
        "is_active": expense["is_active"],
    }
    payload.update(overrides)
    return payload


def test_setup_returns_seeded_steps_and_default_expenses() -> None:
    response = client.get("/api/v1/setup")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "in_progress"
    assert body["progress"] == {"total": 2, "completed": 0, "skipped": 0, "pending": 2}
    assert [step["step_key"] for step in body["steps"]] == ["recurring_expenses", "review"]
    assert [step["path"] for step in body["steps"]] == ["/setup/expenses", "/setup/review"]
    by_code = {expense["code"]: expense for expense in body["expenses"]}
    assert by_code["rent"]["due_day"] == 5
    assert by_code["rent"]["payment_method"] == "bank"
    assert by_code["rent"]["amount"] is None
    assert by_code["salaries"]["due_day"] == 1
    assert by_code["electricity"]["due_day"] == 10
    assert by_code["internet_phone"]["name"] == "Internet and phone"
    assert by_code["internet_phone"]["payment_method"] == "upi"
    assert by_code["internet_phone"]["due_day"] == 15
    assert by_code["loan_emi"]["name"] == "Loan EMI"
    assert by_code["loan_emi"]["is_optional"] is True
    assert by_code["loan_emi"]["due_day"] == 7
    assert by_code["loan_emi"]["payment_method"] == "bank"
    assert all(expense["currency_code"] == "INR" for expense in body["expenses"])
    assert all(expense["is_system"] is True for expense in body["expenses"])


def test_dealer_enters_and_edits_a_default_expense() -> None:
    snapshot = client.get("/api/v1/setup").json()
    rent = _expense(snapshot, "rent")
    response = client.patch(
        f"/api/v1/setup/expenses/{rent['id']}",
        json=_body(rent, name="Shop rent", amount="25000.50", due_day=6, payment_method="upi"),
    )
    assert response.status_code == 200
    updated = _expense(response.json(), "rent")
    assert updated["name"] == "Shop rent"
    assert updated["amount"] == "25000.50"
    assert updated["due_day"] == 6
    assert updated["payment_method"] == "upi"
    assert Decimal(updated["amount"]) == Decimal("25000.50")


def test_required_default_cannot_be_removed_or_switched_off() -> None:
    snapshot = client.get("/api/v1/setup").json()
    rent = _expense(snapshot, "rent")
    removed = client.delete(f"/api/v1/setup/expenses/{rent['id']}")
    assert removed.status_code == 409
    switched_off = client.patch(
        f"/api/v1/setup/expenses/{rent['id']}",
        json=_body(rent, is_active=False),
    )
    assert switched_off.status_code == 422


def test_optional_loan_can_be_turned_off() -> None:
    snapshot = client.get("/api/v1/setup").json()
    loan = _expense(snapshot, "loan_emi")
    response = client.patch(
        f"/api/v1/setup/expenses/{loan['id']}",
        json=_body(loan, is_active=False),
    )
    assert response.status_code == 200
    assert _expense(response.json(), "loan_emi")["is_active"] is False


def test_custom_expense_can_be_added_and_removed() -> None:
    created = client.post(
        "/api/v1/setup/expenses",
        json={"name": "Tea and cleaning", "amount": "1500", "due_day": 3, "payment_method": "cash"},
    )
    assert created.status_code == 201
    custom = next(expense for expense in created.json()["expenses"] if expense["code"] is None)
    assert custom["name"] == "Tea and cleaning"
    assert custom["amount"] == "1500.00"
    assert custom["payment_method"] == "cash"
    assert custom["is_system"] is False
    removed = client.delete(f"/api/v1/setup/expenses/{custom['id']}")
    assert removed.status_code == 200
    assert all(expense["id"] != custom["id"] for expense in removed.json()["expenses"])


def test_invalid_amount_and_due_day_are_rejected() -> None:
    snapshot = client.get("/api/v1/setup").json()
    rent = _expense(snapshot, "rent")
    negative = client.patch(
        f"/api/v1/setup/expenses/{rent['id']}",
        json=_body(rent, amount="-1"),
    )
    assert negative.status_code == 422
    late = client.patch(
        f"/api/v1/setup/expenses/{rent['id']}",
        json=_body(rent, due_day=32),
    )
    assert late.status_code == 422


def test_step_can_be_skipped_and_resumed() -> None:
    skipped = client.post("/api/v1/setup/steps/recurring_expenses/skip")
    assert skipped.status_code == 200
    body = skipped.json()
    assert body["status"] == "in_progress"
    assert body["progress"]["skipped"] == 1
    assert body["steps"][0]["status"] == "skipped"
    resumed = client.post("/api/v1/setup/steps/recurring_expenses/resume")
    assert resumed.status_code == 200
    assert resumed.json()["steps"][0]["status"] == "pending"
    assert resumed.json()["progress"]["pending"] == 2


def test_complete_requires_amounts_then_finishes_only_when_every_step_is_done() -> None:
    blocked = client.post("/api/v1/setup/steps/recurring_expenses/complete")
    assert blocked.status_code == 422
    assert "Rent" in blocked.json()["detail"]
    snapshot = client.get("/api/v1/setup").json()
    for expense in snapshot["expenses"]:
        if expense["code"] == "loan_emi":
            client.patch(f"/api/v1/setup/expenses/{expense['id']}", json=_body(expense, is_active=False))
            continue
        saved = client.patch(
            f"/api/v1/setup/expenses/{expense['id']}",
            json=_body(expense, amount="1000"),
        )
        assert saved.status_code == 200
    completed = client.post("/api/v1/setup/steps/recurring_expenses/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "in_progress"
    assert completed.json()["steps"][0]["status"] == "completed"
    finished = client.post("/api/v1/setup/steps/review/complete")
    assert finished.status_code == 200
    assert finished.json()["status"] == "completed"
    assert finished.json()["progress"]["completed"] == 2
    reopened = client.post("/api/v1/setup/steps/recurring_expenses/resume")
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "in_progress"
    assert reopened.json()["steps"][0]["status"] == "pending"


def test_cross_site_setup_write_is_refused() -> None:
    response = client.post(
        "/api/v1/setup/expenses",
        headers={"Sec-Fetch-Site": "cross-site"},
        json={"name": "Outside", "due_day": 1, "payment_method": "cash"},
    )
    assert response.status_code == 403
