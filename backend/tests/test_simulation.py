import inspect
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_core import PydanticUndefined

from app.api.v1.endpoints.simulation import router as simulation_router
from app.auth.pending import observed_permission
from app.main import app
from tests.owner_session import ensure_owner_session
from app.schemas.simulation import ForecastRequest
from app.services.simulation import PATH_COUNT, run_forecast
from app.utils.dates import workshop_today

client = TestClient(app)


def setup_function() -> None:
    ensure_owner_session(client)


_TOLERANCE = 1e-6
_BACKEND = Path(__file__).resolve().parents[1]


def _zero_swing() -> dict:
    return {
        "tyres_sold": 100,
        "tyres_bought": 90,
        "vehicles_serviced": 40,
        "stock_quantity": 200,
        "selling_price": 5000,
        "purchase_cost": 4000,
        "margin_percent": 20,
        "service_charge": 800,
        "tyres_sold_swing": 0,
        "tyres_bought_swing": 0,
        "vehicles_serviced_swing": 0,
        "stock_quantity_swing": 0,
        "selling_price_swing": 0,
        "purchase_cost_swing": 0,
        "margin_swing": 0,
        "fixed_expenses": 150000,
        "customer_balance": 100000,
        "credit_outstanding": 50000,
        "supplier_balance": 50000,
        "supplier_days": 0,
        "holding_cost_percent": 12,
        "cash_in_hand": 200000,
        "bank_balance": 200000,
        "horizon_months": 1,
        "as_of": "2026-12-15",
    }


def _seeded() -> dict:
    return {
        "tyres_sold": 80,
        "tyres_bought": 70,
        "vehicles_serviced": 30,
        "stock_quantity": 150,
        "selling_price": 4500,
        "purchase_cost": 3600,
        "margin_percent": 18,
        "service_charge": 500,
        "tyres_sold_swing": 12,
        "tyres_bought_swing": 10,
        "vehicles_serviced_swing": 15,
        "stock_quantity_swing": 10,
        "selling_price_swing": 4,
        "purchase_cost_swing": 3,
        "margin_swing": 1.5,
        "fixed_expenses": 120000,
        "customer_balance": 50000,
        "credit_outstanding": 20000,
        "supplier_balance": 200000,
        "supplier_days": 45,
        "holding_cost_percent": 12,
        "cash_in_hand": 100000,
        "bank_balance": 150000,
        "horizon_months": 3,
        "as_of": "2026-12-15",
        "season": [0.8, 1.2, 1, 1, 1, 1, 1, 1, 1, 1, 1.1, 0.9],
    }


def _shortfall() -> dict:
    return {
        "tyres_sold": 10,
        "tyres_bought": 100,
        "vehicles_serviced": 0,
        "stock_quantity": 0,
        "selling_price": 1000,
        "purchase_cost": 5000,
        "margin_percent": 10,
        "service_charge": 0,
        "tyres_sold_swing": 12,
        "tyres_bought_swing": 0,
        "vehicles_serviced_swing": 0,
        "stock_quantity_swing": 0,
        "selling_price_swing": 0,
        "purchase_cost_swing": 0,
        "margin_swing": 0,
        "fixed_expenses": 200000,
        "customer_balance": 0,
        "credit_outstanding": 0,
        "supplier_balance": 0,
        "supplier_days": 0,
        "holding_cost_percent": 0,
        "cash_in_hand": 0,
        "bank_balance": 0,
        "horizon_months": 1,
        "as_of": "2026-12-15",
    }


def _post(body: dict):
    return client.post("/api/v1/simulation/forecast", json=body)


def _assert_close(actual: dict, expected: tuple[float, float, float]) -> None:
    assert actual["low"] == pytest.approx(expected[0], abs=_TOLERANCE)
    assert actual["likely"] == pytest.approx(expected[1], abs=_TOLERANCE)
    assert actual["high"] == pytest.approx(expected[2], abs=_TOLERANCE)


def _assert_exact(actual: dict, value: float) -> None:
    assert actual == {"low": value, "likely": value, "high": value}


def test_zero_swing_matches_the_exact_rupees() -> None:
    response = _post(_zero_swing())
    assert response.status_code == 200
    body = response.json()
    _assert_exact(body["sales"], 532000)
    _assert_exact(body["profit"], -26000)
    _assert_exact(body["lowest_cash"], 414000)
    assert body["shortfall_probability"] == 0
    assert body["season_source"] == "flat"
    month = body["months"][0]
    assert month["name"] == "Dec 26"
    _assert_exact(month["sales"], 532000)
    _assert_exact(month["profit"], -26000)
    _assert_exact(month["money_in"], 582000)
    _assert_exact(month["paid_to_suppliers"], 410000)
    assert month["fixed_expenses"] == 150000
    _assert_exact(month["closing_cash"], 414000)
    assert body["totals"] == {
        "sales": 532000,
        "profit": -26000,
        "money_in": 582000,
        "paid_to_suppliers": 410000,
        "fixed_expenses": 150000,
    }
    assert "closing_cash" not in body["totals"]


def test_seeded_path_matches_within_tolerance_and_pays_suppliers_100000_in_month_one() -> None:
    draw = run_forecast(ForecastRequest.model_validate(_seeded()))
    assert len(draw.supplier_payments_by_month[0]) == PATH_COUNT
    assert draw.supplier_payments_by_month[0] == (100000.0,) * PATH_COUNT

    response = _post(_seeded())
    assert response.status_code == 200
    body = response.json()
    _assert_close(body["sales"], (942789.8244195407, 1121203.1795370753, 1305669.2233680629))
    _assert_close(body["profit"], (-176353.52683760272, -139223.09880008863, -99630.8513044577))
    _assert_close(body["lowest_cash"], (290242.0901660462, 353663.1854671877, 405937.7343202779))
    assert body["shortfall_probability"] == 0
    assert body["season_source"] == "supplied"
    assert [month["name"] for month in body["months"]] == ["Dec 26", "Jan 27", "Feb 27"]

    first, second, third = body["months"]
    _assert_close(first["sales"], (250718.5926518164, 299199.5350909133, 351250.80252487306))
    _assert_close(first["profit"], (-72021.96197376594, -62065.77048245598, -50393.88562392558))
    _assert_close(first["money_in"], (280718.59265181643, 329199.5350909133, 381250.80252487306))
    _assert_exact(first["paid_to_suppliers"], 100000)
    _assert_close(first["closing_cash"], (305739.385042956, 353663.1854671877, 405937.7343202779))

    _assert_close(second["sales"], (375214.97934681113, 449995.6305488883, 527099.2449569608))
    _assert_close(second["profit"], (-45403.77953868896, -30568.398560694535, -14666.327435961313))
    assert second["money_in"] == second["sales"]
    _assert_close(second["paid_to_suppliers"], (186977.97732938355, 201087.74711813012, 216135.43824078908))
    _assert_close(second["closing_cash"], (356007.42761717737, 475805.7269089125, 602131.4312825797))

    _assert_close(third["sales"], (313291.727306237, 371987.7517945012, 438084.4690686295))
    _assert_close(third["profit"], (-58909.46746133462, -46527.34473882019, -32578.066774382725))
    assert third["money_in"] == third["sales"]
    _assert_close(third["paid_to_suppliers"], (216207.4347921638, 251531.67426312633, 288058.6184073861))
    _assert_close(third["closing_cash"], (292319.2786392438, 470331.09666816855, 661626.758088936))
    assert body["totals"]["fixed_expenses"] == 360000
    assert body["totals"]["sales"] == pytest.approx(
        first["sales"]["likely"] + second["sales"]["likely"] + third["sales"]["likely"],
        abs=_TOLERANCE,
    )


def test_shortfall_fixture_has_probability_one() -> None:
    response = _post(_shortfall())
    assert response.status_code == 200
    body = response.json()
    assert body["shortfall_probability"] == 1
    assert body["season_source"] == "flat"
    _assert_close(body["lowest_cash"], (-691651.2370493643, -690100.9311161714, -688522.5632849332))


def test_the_same_request_returns_the_same_json() -> None:
    first = _post(_seeded())
    second = _post(_seeded())
    assert first.status_code == 200
    assert first.json() == second.json()


def test_as_of_changes_the_month_names_and_not_the_draw() -> None:
    june = _zero_swing()
    june["as_of"] = "2026-06-01"
    december = _post(_zero_swing()).json()
    june_body = _post(june).json()
    assert december["months"][0]["name"] == "Dec 26"
    assert june_body["months"][0]["name"] == "Jun 26"
    december["months"][0]["name"] = june_body["months"][0]["name"]
    assert december == june_body


def test_an_omitted_date_uses_the_workshop_month() -> None:
    body = _zero_swing()
    del body["as_of"]
    response = _post(body)
    assert response.status_code == 200
    today = workshop_today()
    month_index = today.month - 1
    expected = f"{('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')[month_index]} {today.year % 100:02d}"
    assert response.json()["months"][0]["name"] == expected


def test_a_later_horizon_names_each_calendar_month() -> None:
    body = _zero_swing()
    body["horizon_months"] = 12
    body["as_of"] = "2026-12-15"
    response = _post(body)
    assert response.status_code == 200
    names = [month["name"] for month in response.json()["months"]]
    assert names[0] == "Dec 26"
    assert names[1] == "Jan 27"
    assert names[-1] == "Nov 27"
    assert len(names) == 12


def test_zero_amounts_are_accepted_and_zero_cash_is_not_a_shortfall() -> None:
    body = _zero_swing()
    for field in (
        "tyres_sold",
        "tyres_bought",
        "vehicles_serviced",
        "stock_quantity",
        "selling_price",
        "purchase_cost",
        "margin_percent",
        "service_charge",
        "fixed_expenses",
        "customer_balance",
        "credit_outstanding",
        "supplier_balance",
        "supplier_days",
        "holding_cost_percent",
        "cash_in_hand",
        "bank_balance",
    ):
        body[field] = 0
    response = _post(body)
    assert response.status_code == 200
    payload = response.json()
    assert payload["shortfall_probability"] == 0
    _assert_exact(payload["months"][0]["closing_cash"], 0)
    _assert_exact(payload["sales"], 0)


def test_tyres_sold_of_zero_is_calculated() -> None:
    body = _zero_swing()
    body["tyres_sold"] = 0
    response = _post(body)
    assert response.status_code == 200
    _assert_exact(response.json()["sales"], 32000)


def test_an_ignored_cash_figure_does_not_change_the_opening_balance() -> None:
    body = _zero_swing()
    body["cash"] = 600000
    response = _post(body)
    assert response.status_code == 200
    _assert_exact(response.json()["months"][0]["closing_cash"], 414000)


@pytest.mark.parametrize("horizon", [1, 3, 6, 12])
def test_documented_horizons_are_accepted(horizon: int) -> None:
    body = _zero_swing()
    body["horizon_months"] = horizon
    response = _post(body)
    assert response.status_code == 200
    assert len(response.json()["months"]) == horizon


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("margin_percent", -20),
        ("margin_percent", 60),
        ("margin_swing", 0),
        ("margin_swing", 0.5),
        ("margin_swing", 5),
        ("tyres_sold_swing", 40),
        ("supplier_days", 90),
        ("holding_cost_percent", 30),
    ],
)
def test_documented_boundaries_are_accepted(field: str, value: float) -> None:
    body = _zero_swing()
    body[field] = value
    assert _post(body).status_code == 200


def test_forecast_fields_have_no_server_default() -> None:
    for name in (
        "tyres_sold",
        "tyres_bought",
        "vehicles_serviced",
        "stock_quantity",
        "selling_price",
        "purchase_cost",
        "margin_percent",
        "service_charge",
        "tyres_sold_swing",
        "tyres_bought_swing",
        "vehicles_serviced_swing",
        "stock_quantity_swing",
        "selling_price_swing",
        "purchase_cost_swing",
        "margin_swing",
        "cash_in_hand",
        "bank_balance",
        "fixed_expenses",
        "customer_balance",
        "credit_outstanding",
        "supplier_balance",
        "supplier_days",
        "holding_cost_percent",
        "horizon_months",
    ):
        assert ForecastRequest.model_fields[name].is_required()
        assert ForecastRequest.model_fields[name].default is PydanticUndefined
    assert not ForecastRequest.model_fields["as_of"].is_required()
    assert not ForecastRequest.model_fields["season"].is_required()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tyres_sold", None),
        ("bank_balance", None),
        ("margin_percent", None),
        ("fixed_expenses", None),
        ("customer_balance", None),
        ("supplier_days", None),
    ],
)
def test_null_fields_are_rejected(field: str, value: object) -> None:
    body = _zero_swing()
    body[field] = value
    response = _post(body)
    assert response.status_code == 422
    assert field in response.text


@pytest.mark.parametrize(
    "field",
    ["tyres_sold", "bank_balance", "margin_percent", "tyres_sold_swing", "fixed_expenses", "supplier_balance"],
)
def test_missing_fields_are_rejected(field: str) -> None:
    body = _zero_swing()
    del body[field]
    response = _post(body)
    assert response.status_code == 422
    assert field in response.text


def test_an_empty_body_is_rejected() -> None:
    assert _post({}).status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("margin_percent", 61),
        ("margin_percent", -21),
        ("margin_swing", 1.2),
        ("margin_swing", 5.5),
        ("margin_swing", -0.5),
        ("tyres_sold_swing", 41),
        ("tyres_sold_swing", -1),
        ("tyres_sold", -1),
        ("cash_in_hand", -1),
        ("bank_balance", -1),
        ("fixed_expenses", -1),
        ("customer_balance", -1),
        ("credit_outstanding", -1),
        ("supplier_balance", -1),
        ("supplier_days", -1),
        ("supplier_days", 91),
        ("supplier_days", 45.5),
        ("holding_cost_percent", -1),
        ("holding_cost_percent", 31),
        ("horizon_months", 2),
        ("horizon_months", 0),
        ("horizon_months", 24),
        ("selling_price", -10),
        ("service_charge", -1),
    ],
)
def test_out_of_range_values_are_rejected(field: str, value: object) -> None:
    body = _zero_swing()
    body[field] = value
    assert _post(body).status_code == 422


@pytest.mark.parametrize(
    "season",
    [
        [1, 1, 1],
        [1] * 11,
        [1] * 13,
        [],
        [0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [-1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ],
)
def test_a_season_of_the_wrong_shape_is_rejected(season: list[float]) -> None:
    body = _zero_swing()
    body["season"] = season
    assert _post(body).status_code == 422


def test_a_null_season_is_flat() -> None:
    body = _zero_swing()
    body["season"] = None
    response = _post(body)
    assert response.status_code == 200
    assert response.json()["season_source"] == "flat"


def test_an_invalid_date_is_rejected() -> None:
    body = _zero_swing()
    body["as_of"] = "2026-13-01"
    assert _post(body).status_code == 422


def test_forecast_handler_does_not_open_a_database_session() -> None:
    route = next(item for item in simulation_router.routes if item.path == "/simulation/forecast")
    assert route.methods == {"POST"}
    assert observed_permission(route.dependant) == ("module", "simulation")
    assert set(inspect.signature(route.endpoint).parameters) == {"payload"}
    assert "/api/v1/simulation/forecast" in app.openapi()["paths"]
    for relative in ("app/services/simulation.py", "app/api/v1/endpoints/simulation.py", "app/schemas/simulation.py"):
        source = (_BACKEND / relative).read_text()
        assert "sqlalchemy" not in source
        assert "get_db" not in source
        assert "Session" not in source
        assert "numpy" not in source
        assert "import random" not in source
    assert route.endpoint(ForecastRequest.model_validate(_zero_swing())).season_source == "flat"
