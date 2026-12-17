import inspect
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.v1.endpoints.buy_ahead import router as buy_ahead_router
from app.auth.pending import observed_permission
from app.main import app
from tests.owner_session import ensure_owner_session

client = TestClient(app)


def setup_function() -> None:
    ensure_owner_session(client)


_BACKEND = Path(__file__).resolve().parents[1]
_NETS = [0, 784, 1900, 2604, 3276, 4224, 4816, 5376, 5904, 6636, 7084, 7500, 8064, 8400]
_NO_ORDER = (
    "a scenario can be entered, and a reliable order quantity cannot be "
    "calculated until stock and the last 90 days of sales are available."
)
_CALCULATED = {
    "recommended_week",
    "week",
    "quantity",
    "saving",
    "holding_cost",
    "net_saving",
    "money_needed",
    "cash_left",
    "credit",
    "credit_claimable",
    "weekly_net_savings",
}


def _size(
    size: str = "195/65 R15",
    pattern: str = "Pilot",
    sold_90: int = 30,
    stock: float = 5,
    purchase_cost: float = 4000,
) -> dict:
    return {
        "size": size,
        "pattern": pattern,
        "sold_90": sold_90,
        "stock": stock,
        "purchase_cost": purchase_cost,
    }


def _rise(**overrides: object) -> dict:
    body: dict = {
        "brand": "  Example Brand  ",
        "price_change_percent": 10,
        "effective_on": "2027-01-14",
        "holding_cost_percent": 2,
        "cash_in_hand": 300000,
        "bank_balance": 200000,
        "as_of": "2026-12-15",
        "sizes": [_size(), _size(size="155/70 R13", pattern="", sold_90=2, stock=4, purchase_cost=1000)],
    }
    body.update(overrides)
    return body


def _post(body: dict):
    return client.post("/api/v1/simulation/buy-ahead", json=body)


def test_week_13_fixture_matches_the_published_figures() -> None:
    response = _post(_rise())
    assert response.status_code == 200
    body = response.json()
    assert body["order_possible"] is True
    assert body["excluded_count"] == 1
    assert body["brand"] == "Example Brand"
    assert body["recommended_week"] == 13
    assert body["week"] == 13
    assert body["quantity"] == 30
    assert body["saving"] == 12000
    assert body["holding_cost"] == 3600
    assert body["net_saving"] == 8400
    assert body["money_needed"] == 141600
    assert body["cash_left"] == 358400
    assert body["credit"] == 0
    assert body["credit_claimable"] is False
    assert body["weekly_net_savings"] == _NETS
    assert "message" not in body
    assert len(body["sizes"]) == 1
    size = body["sizes"][0]
    assert size["size"] == "195/65 R15"
    assert size["pattern"] == "Pilot"
    assert size["monthly_pace"] == 10
    assert size["expected_stock"] == 0
    assert size["quantity"] == 30
    assert size["weeks_stock_now"] == 2
    assert size["weeks_covered_after"] == 13


def test_cash_floor_recommends_week_9_and_a_requested_week_10_is_still_returned() -> None:
    response = _post(_rise(cash_in_hand=100000, bank_balance=100000))
    assert response.status_code == 200
    body = response.json()
    assert body["recommended_week"] == 9
    assert body["week"] == 9
    assert body["quantity"] == 21
    assert body["net_saving"] == 6636
    assert body["money_needed"] == 99120
    assert body["cash_left"] == 100880
    assert body["sizes"][0]["weeks_stock_now"] == 2
    assert body["sizes"][0]["weeks_covered_after"] == 9

    requested = _post(_rise(cash_in_hand=100000, bank_balance=100000, weeks=10))
    assert requested.status_code == 200
    chosen = requested.json()
    assert chosen["recommended_week"] == 9
    assert chosen["week"] == 10
    assert chosen["quantity"] == 23
    assert chosen["saving"] == 9200
    assert chosen["holding_cost"] == 2116
    assert chosen["net_saving"] == 7084
    assert chosen["money_needed"] == 108560
    assert chosen["cash_left"] == 91440
    assert chosen["order_possible"] is True
    assert chosen["sizes"][0]["weeks_covered_after"] == 10


def test_opening_cash_below_the_floor_recommends_week_0() -> None:
    response = _post(_rise(cash_in_hand=50000, bank_balance=0))
    assert response.status_code == 200
    body = response.json()
    assert body["recommended_week"] == 0
    assert body["week"] == 0
    assert body["quantity"] == 0
    assert body["cash_left"] == 50000
    assert body["order_possible"] is False
    assert body["weekly_net_savings"] == _NETS
    assert body["sizes"][0]["weeks_stock_now"] == 2
    assert body["sizes"][0]["weeks_covered_after"] == 0


def test_five_percent_fall_returns_credit_and_fourteen_zero_nets() -> None:
    response = _post(
        _rise(
            price_change_percent=-5,
            sizes=[_size(stock=40)],
        )
    )
    assert response.status_code == 200
    body = response.json()
    assert body["order_possible"] is False
    assert body["quantity"] == 0
    assert body["credit"] == 6000
    assert body["credit_claimable"] is True
    assert body["weekly_net_savings"] == [0] * 14
    assert body["recommended_week"] == 0
    size = body["sizes"][0]
    assert size["expected_stock"] == 30
    assert size["quantity"] == 0
    assert size["credit"] == 6000
    assert size["weeks_stock_now"] == 17
    assert size["weeks_covered_after"] == 13


def test_credit_threshold_uses_the_total_and_keeps_the_calculated_amount() -> None:
    claimable = _post(
        _rise(
            price_change_percent=-5,
            sizes=[
                _size(size="195/65 R15", stock=12),
                _size(size="205/55 R16", pattern="Second", stock=10.5),
            ],
        )
    )
    assert claimable.status_code == 200
    claimed = claimable.json()
    assert claimed["credit"] == 500
    assert claimed["credit_claimable"] is True
    assert [row["credit"] for row in claimed["sizes"]] == [400, 100]
    assert claimed["order_possible"] is False

    short = _post(
        _rise(
            price_change_percent=-5,
            sizes=[
                _size(size="195/65 R15", stock=12),
                _size(size="205/55 R16", pattern="Second", sold_90=9, stock=4, purchase_cost=1980),
            ],
        )
    )
    assert short.status_code == 200
    withheld = short.json()
    assert withheld["credit"] == 499
    assert withheld["credit_claimable"] is False
    assert [row["credit"] for row in withheld["sizes"]] == [400, 99]


def test_display_weeks_use_rounded_expected_stock_and_money_uses_the_unrounded_value() -> None:
    response = _post(
        _rise(
            price_change_percent=-5,
            sizes=[_size(stock=11.25)],
        )
    )
    assert response.status_code == 200
    size = response.json()["sizes"][0]
    assert size["expected_stock"] == 1.25
    assert size["credit"] == 250
    assert size["weeks_stock_now"] == 5
    assert size["weeks_covered_after"] == 0
    assert response.json()["credit"] == 250


def test_a_positive_half_quantity_rounds_upward() -> None:
    response = _post(
        _rise(
            weeks=3,
            sizes=[_size(sold_90=3, stock=1.1923609508423725, pattern="Half")],
        )
    )
    assert response.status_code == 200
    body = response.json()
    assert body["quantity"] == 1
    assert body["order_possible"] is True
    assert body["sizes"][0]["quantity"] == 1
    assert body["sizes"][0]["weeks_stock_now"] == 5
    assert body["sizes"][0]["weeks_covered_after"] == 4


def test_quantity_uses_unrounded_expected_stock() -> None:
    response = _post(_rise(weeks=1, sizes=[_size(stock=11.6)]))
    assert response.status_code == 200
    size = response.json()["sizes"][0]
    assert size["expected_stock"] == 11.6 - 10
    assert size["quantity"] == 1


def test_weeks_stock_now_is_returned_for_a_fall_and_a_rise() -> None:
    rise = _post(_rise(weeks=0))
    fall = _post(_rise(price_change_percent=-5, weeks=0, sizes=[_size(stock=40)]))
    assert rise.status_code == 200
    assert fall.status_code == 200
    assert rise.json()["sizes"][0]["weeks_stock_now"] == 2
    assert fall.json()["sizes"][0]["weeks_stock_now"] == 17
    assert "weeks_covered_after" in rise.json()["sizes"][0]
    assert "weeks_covered_after" in fall.json()["sizes"][0]


def test_omitted_and_empty_sizes_return_the_no_order_message() -> None:
    for sizes in (None, []):
        body = _rise()
        body["sizes"] = sizes
        response = _post(body)
        assert response.status_code == 200
        payload = response.json()
        assert payload["order_possible"] is False
        assert payload["message"] == _NO_ORDER
        assert payload["excluded_count"] == 0
        assert payload["sizes"] == []
        assert _CALCULATED.isdisjoint(payload)


def test_rows_below_three_sales_are_an_empty_recommendation() -> None:
    response = _post(
        _rise(
            sizes=[
                _size(size="145/80 R12", sold_90=0),
                _size(size="155/70 R13", sold_90=1),
                _size(size="165/65 R14", sold_90=2),
            ]
        )
    )
    assert response.status_code == 200
    body = response.json()
    assert body["order_possible"] is False
    assert body["excluded_count"] == 3
    assert body["sizes"] == []
    assert "message" not in body
    assert _CALCULATED.isdisjoint(body)


def test_a_zero_price_change_buys_nothing_and_claims_nothing() -> None:
    response = _post(_rise(price_change_percent=0, sizes=[_size(stock=40)]))
    assert response.status_code == 200
    body = response.json()
    assert body["quantity"] == 0
    assert body["credit"] == 0
    assert body["credit_claimable"] is False
    assert body["order_possible"] is False
    assert body["weekly_net_savings"] == [0] * 14


def test_a_null_week_uses_the_recommendation() -> None:
    response = _post(_rise(weeks=None))
    assert response.status_code == 200
    assert response.json()["week"] == 13


def test_the_same_request_returns_the_same_json() -> None:
    body = _rise()
    assert _post(body).json() == _post(body).json()


def test_missing_null_and_out_of_range_values_are_rejected(field: str, value: object) -> None:
    body = _rise()
    body[field] = value
    assert _post(body).status_code == 422


def test_missing_holding_cost_is_rejected() -> None:
    body = _rise()
    del body["holding_cost_percent"]
    assert _post(body).status_code == 422


def test_a_date_on_the_anchor_is_rejected() -> None:
    assert _post(_rise(effective_on="2026-12-15")).status_code == 422


def test_a_past_date_without_an_anchor_is_rejected() -> None:
    body = _rise(effective_on="2000-01-01")
    del body["as_of"]
    assert _post(body).status_code == 422


def test_holding_cost_of_one_half_is_accepted() -> None:
    response = _post(_rise(holding_cost_percent=0.5, sizes=[]))
    assert response.status_code == 200
    assert response.json()["message"] == _NO_ORDER


def test_a_size_that_sold_three_is_kept() -> None:
    response = _post(_rise(sizes=[_size(sold_90=3, stock=0), _size(size="155/70 R13", sold_90=2)]))
    assert response.status_code == 200
    body = response.json()
    assert body["excluded_count"] == 1
    assert len(body["sizes"]) == 1
    assert body["sizes"][0]["monthly_pace"] == 1


def test_buy_ahead_handler_does_not_open_a_database_session() -> None:
    route = next(item for item in buy_ahead_router.routes if item.path == "/simulation/buy-ahead")
    assert route.methods == {"POST"}
    assert observed_permission(route.dependant) == ("module", "simulation")
    assert set(inspect.signature(route.endpoint).parameters) == {"payload"}
    assert "/api/v1/simulation/buy-ahead" in app.openapi()["paths"]
    for relative in (
        "app/services/buy_ahead.py",
        "app/api/v1/endpoints/buy_ahead.py",
        "app/schemas/buy_ahead.py",
    ):
        source = (_BACKEND / relative).read_text()
        assert "sqlalchemy" not in source
        assert "get_db" not in source
        assert "Session" not in source
        assert "numpy" not in source
        assert "import random" not in source


def pytest_generate_tests(metafunc) -> None:
    if metafunc.function.__name__ != "test_missing_null_and_out_of_range_values_are_rejected":
        return
    metafunc.parametrize(
        ("field", "value"),
        [
            ("brand", None),
            ("brand", "   "),
            ("price_change_percent", None),
            ("price_change_percent", "inf"),
            ("holding_cost_percent", None),
            ("holding_cost_percent", 0.49),
            ("cash_in_hand", -1),
            ("bank_balance", None),
            ("weeks", 14),
            ("weeks", -1),
            ("effective_on", "2026-13-01"),
        ],
    )
