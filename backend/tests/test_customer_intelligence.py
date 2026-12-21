"""Customer purchase profiles are calculated from in-memory records only."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.sql.elements import BinaryExpression, BindParameter, BooleanClauseList
from sqlalchemy.sql.operators import in_op

from app.auth.errors import AuthFailure
from app.models.access import Location, User
from app.models.billing import Customer, SalesBill, SalesBillLine, SalesBillService, Vehicle
from app.models.inventory import StockLot
from app.models.products import CatalogueBrand, FreeServiceRule, Product, ServicePrice, TyreSize
from app.services.billing_admin import _BILL_SERVICES, _reg_key
from app.services.customer_intelligence import customer_purchase_insights, customer_purchase_profile


class _FakeQuery:
    def __init__(self, session: FakeSession, entities: tuple[object, ...]) -> None:
        self.session = session
        self.entities = entities
        self._join_bill = False
        self._criteria: list[object] = []
        self._grouped = False

    def join(self, model: type, *_criteria: object) -> _FakeQuery:
        if model is SalesBill:
            self._join_bill = True
        return self

    def filter(self, *criteria: object) -> _FakeQuery:
        self._criteria.extend(criteria)
        return self

    def order_by(self, *_criteria: object) -> _FakeQuery:
        return self

    def group_by(self, *_criteria: object) -> _FakeQuery:
        self._grouped = True
        return self

    def one_or_none(self) -> object | None:
        rows = self.all()
        if not rows:
            return None
        if len(rows) > 1:
            raise AssertionError("Expected one row.")
        return rows[0]

    def one(self) -> object:
        row = self.one_or_none()
        if row is None:
            raise AssertionError("Expected one row.")
        return row

    def first(self) -> object | None:
        rows = self.all()
        return rows[0] if rows else None

    def all(self) -> list[object]:
        pairs = self._pairs()
        matched = [pair for pair in pairs if all(_matches_pair(pair, item) for item in self._criteria)]
        if self._grouped:
            totals: dict[int, int] = {}
            for pair in matched:
                lot = pair[0]
                assert isinstance(lot, StockLot)
                totals[lot.product_id] = totals.get(lot.product_id, 0) + int(lot.quantity_unsold)
            return [(product_id, quantity) for product_id, quantity in totals.items()]
        if len(self.entities) == 1 and isinstance(self.entities[0], type):
            return [pair[0] for pair in matched]
        projected = []
        for pair in matched:
            values = []
            for entity in self.entities:
                values.append(_value(pair, entity))
            projected.append(tuple(values))
        return projected

    def _pairs(self) -> list[tuple[object, ...]]:
        model, _key = _model_and_key(self.entities[0])
        rows = self.session.rows.get(model, [])
        if not self._join_bill:
            return [(row,) for row in rows]
        bills = {bill.id: bill for bill in self.session.rows.get(SalesBill, [])}
        pairs = []
        for row in rows:
            bill = bills.get(getattr(row, "bill_id", None))
            if bill is not None:
                pairs.append((row, bill))
        return pairs


class FakeSession:
    """Answers profile and recommendation queries without opening a database connection."""

    def __init__(
        self,
        *,
        customers: list[Customer] | None = None,
        vehicles: list[Vehicle] | None = None,
        bills: list[SalesBill] | None = None,
        lines: list[SalesBillLine] | None = None,
        services: list[SalesBillService] | None = None,
        products: list[Product] | None = None,
        brands: list[CatalogueBrand] | None = None,
        sizes: list[TyreSize] | None = None,
        lots: list[StockLot] | None = None,
        locations: list[Location] | None = None,
        rules: list[FreeServiceRule] | None = None,
        service_prices: list[ServicePrice] | None = None,
    ) -> None:
        self.rows = {
            Customer: list(customers or []),
            Vehicle: list(vehicles or []),
            SalesBill: list(bills or []),
            SalesBillLine: list(lines or []),
            SalesBillService: list(services or []),
            Product: list(products or []),
            CatalogueBrand: list(brands or []),
            TyreSize: list(sizes or []),
            StockLot: list(lots or []),
            Location: list(locations or []),
            FreeServiceRule: list(rules or []),
            ServicePrice: list(service_prices or []),
        }
        self.writes = 0

    def query(self, *entities: object) -> _FakeQuery:
        return _FakeQuery(self, entities)

    def commit(self) -> None:
        self.writes += 1
        raise AssertionError("The purchase profile must stay read-only.")

    def add(self, _row: object) -> None:
        self.writes += 1
        raise AssertionError("The purchase profile must stay read-only.")

    def delete(self, _row: object) -> None:
        self.writes += 1
        raise AssertionError("The purchase profile must stay read-only.")

    def flush(self) -> None:
        self.writes += 1
        raise AssertionError("The purchase profile must stay read-only.")


_TABLE_MODELS = {
    "customers": Customer,
    "vehicles": Vehicle,
    "sales_bills": SalesBill,
    "sales_bill_lines": SalesBillLine,
    "sales_bill_services": SalesBillService,
    "products": Product,
    "catalogue_brands": CatalogueBrand,
    "tyre_sizes": TyreSize,
    "stock_lots": StockLot,
    "locations": Location,
    "free_service_rules": FreeServiceRule,
    "service_prices": ServicePrice,
}


def _model_and_key(entity: object) -> tuple[type, str | None]:
    if isinstance(entity, type):
        return entity, None
    table = getattr(entity, "table", None)
    key = getattr(entity, "key", None) or getattr(entity, "name", None)
    if table is None or key is None:
        raise AssertionError(f"Unsupported query entity: {entity!r}")
    return _TABLE_MODELS[table.name], str(key)


def _value(pair: tuple[object, ...], entity: object) -> object:
    model, key = _model_and_key(entity)
    for row in pair:
        if isinstance(row, model):
            return row if key is None else getattr(row, key)
    raise AssertionError(f"No row for {entity!r}")


def _matches_pair(pair: tuple[object, ...], criterion: object) -> bool:
    if isinstance(criterion, BooleanClauseList):
        return all(_matches_pair(pair, clause) for clause in criterion.clauses)
    if not isinstance(criterion, BinaryExpression):
        raise AssertionError(f"Unsupported filter: {criterion!r}")
    actual = _value(pair, criterion.left)
    expected = criterion.right.value if isinstance(criterion.right, BindParameter) else criterion.right
    name = getattr(criterion.operator, "__name__", "")
    if criterion.operator is in_op or name in {"in_op", "contains"}:
        return actual in list(expected)
    if name in {"eq", "is_"}:
        return actual == expected
    if name == "ge":
        return actual >= expected
    if name == "gt":
        return actual > expected
    raise AssertionError(f"Unsupported operator: {criterion.operator!r}")


def _actor(workshop_id: int = 1) -> User:
    return User(
        id=1,
        dealer_setup_id=workshop_id,
        name="Profile owner",
        mobile="9000000911",
        role="owner",
        password_hash="hash",
        is_active=True,
        all_locations=True,
    )


def _customer(**overrides: object) -> Customer:
    values = {
        "id": 20,
        "dealer_setup_id": 1,
        "name": "Chitra Nair",
        "mobile": "6100000075",
        "source_customer_id": "SYN0075",
        "segment": "Private",
        "gstin": "32ABCDE1234F1Z5",
        "email": "chitra@example.test",
    }
    values.update(overrides)
    return Customer(**values)


def _vehicle(**overrides: object) -> Vehicle:
    values = {
        "id": 1,
        "customer_id": 20,
        "vehicle_no": "KL 99 SY 0020",
        "reg_key": "KL99SY0020",
        "model": "Swift",
        "size": "185/65 R15",
        "odometer": 18420,
    }
    values.update(overrides)
    return Vehicle(**values)


def _bill(**overrides: object) -> SalesBill:
    values = {
        "id": 1,
        "dealer_setup_id": 1,
        "customer_id": 20,
        "number": "INV/26-27/0001",
        "bill_date": date(2026, 1, 10),
        "service_only": False,
        "tyre_count": 2,
    }
    values.update(overrides)
    return SalesBill(**values)


def _line(**overrides: object) -> SalesBillLine:
    values = {
        "id": 1,
        "bill_id": 1,
        "product_id": 7,
        "brand_code": "MRF",
        "brand_name": "MRF",
        "size": "185/65 R15",
        "pattern": "ZLX",
        "quantity": 2,
    }
    values.update(overrides)
    return SalesBillLine(**values)


def _service(**overrides: object) -> SalesBillService:
    values = {
        "id": 1,
        "bill_id": 1,
        "name": "Alignment",
        "quantity": 1,
        "free": False,
    }
    values.update(overrides)
    return SalesBillService(**values)


def _profile(session: FakeSession, customer_id: int = 20, workshop_id: int = 1) -> dict:
    return customer_purchase_profile(session, _actor(workshop_id), customer_id)


def test_normal_customer_profile_uses_saved_bills_and_hides_contact_fields() -> None:
    session = FakeSession(
        customers=[_customer()],
        vehicles=[_vehicle()],
        bills=[
            _bill(id=1, number="INV/25-26/0001", bill_date=date(2025, 2, 1), tyre_count=4),
            _bill(id=2, number="INV/26-27/0008", bill_date=date(2026, 6, 1), tyre_count=2),
            _bill(id=3, number="INV/26-27/0009", bill_date=date(2026, 6, 20), service_only=True, tyre_count=0),
        ],
        lines=[
            _line(id=1, bill_id=1, quantity=4),
            _line(id=2, bill_id=2, brand_code="APL", brand_name="Apollo", pattern="Amazer", size="175/65 R14", quantity=2),
        ],
        services=[
            _service(id=1, bill_id=1, name="Alignment", free=True),
            _service(id=2, bill_id=3, name="Rotation", free=False),
        ],
    )
    profile = _profile(session)
    assert profile["customer"] == {
        "id": 20,
        "name": "Chitra Nair",
        "segment": "Private",
        "source_customer_id": "SYN0075",
    }
    assert "mobile" not in profile["customer"]
    assert "email" not in profile["customer"]
    assert "gstin" not in profile["customer"]
    assert profile["purchase_summary"] == {
        "bill_count": 3,
        "tyre_bill_count": 2,
        "service_only_bill_count": 1,
        "first_bill_date": "2025-02-01",
        "latest_bill_date": "2026-06-20",
        "tyre_quantity": 6,
    }
    assert profile["purchase_frequency"] == {"bill_count": 3, "span_days": 504}
    assert session.writes == 0


def test_customer_with_no_bills_returns_an_empty_profile() -> None:
    session = FakeSession(customers=[_customer(mobile=None)], vehicles=[_vehicle(size="", odometer=None)])
    profile = _profile(session)
    assert profile["purchase_summary"] == {
        "bill_count": 0,
        "tyre_bill_count": 0,
        "service_only_bill_count": 0,
        "first_bill_date": None,
        "latest_bill_date": None,
        "tyre_quantity": 0,
    }
    assert profile["purchase_frequency"] == {"bill_count": 0, "span_days": 0}
    assert profile["brand_preferences"] == []
    assert profile["tyre_sizes"] == []
    assert profile["patterns"] == []
    assert profile["repeat_purchases"] == []
    assert profile["latest_tyre_purchase"] is None
    assert profile["service_history"] == []
    assert profile["vehicles"] == [
        {"vehicle_no": "KL 99 SY 0020", "model": "Swift", "size": None, "odometer": None}
    ]


def test_service_only_history_has_no_tyre_facts() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[
            _bill(id=4, number="INV/26-27/0100", bill_date=date(2026, 3, 4), service_only=True, tyre_count=0),
            _bill(id=5, number="INV/26-27/0101", bill_date=date(2026, 4, 4), service_only=True, tyre_count=0),
        ],
        services=[_service(id=8, bill_id=4, name="Puncture", free=False)],
    )
    profile = _profile(session)
    assert profile["purchase_summary"]["bill_count"] == 2
    assert profile["purchase_summary"]["tyre_bill_count"] == 0
    assert profile["purchase_summary"]["service_only_bill_count"] == 2
    assert profile["purchase_summary"]["tyre_quantity"] == 0
    assert profile["latest_tyre_purchase"] is None
    assert profile["brand_preferences"] == []
    assert profile["service_history"] == [
        {
            "name": "Puncture",
            "service_entries": 1,
            "free_service_entries": 0,
            "paid_service_entries": 1,
            "count_basis": "service_lines",
        }
    ]


def test_multiple_vehicles_keep_recorded_fields_only() -> None:
    session = FakeSession(
        customers=[_customer()],
        vehicles=[
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", model="City", size="", odometer=9000),
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", model="", size="185/65 R15", odometer=None),
        ],
    )
    profile = _profile(session)
    assert profile["vehicles"] == [
        {"vehicle_no": "KL 99 SY 0020", "model": None, "size": "185/65 R15", "odometer": None},
        {"vehicle_no": "KL 99 SY 0021", "model": "City", "size": None, "odometer": 9000},
    ]


def test_multiple_tyre_sizes_are_aggregated_separately() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[
            _bill(id=1, bill_date=date(2025, 1, 1), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 1, 1), tyre_count=4),
        ],
        lines=[
            _line(id=1, bill_id=1, size="185/65 R15", quantity=2),
            _line(id=2, bill_id=2, size="205/55 R16", quantity=4),
        ],
    )
    profile = _profile(session)
    assert profile["tyre_sizes"] == [
        {"size": "205/55 R16", "quantity": 4},
        {"size": "185/65 R15", "quantity": 2},
    ]


def test_repeated_brand_pattern_and_size_are_reported() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[
            _bill(id=1, bill_date=date(2025, 5, 1), tyre_count=4),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 5, 1), tyre_count=2),
            _bill(id=3, number="INV/26-27/0003", bill_date=date(2026, 8, 1), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, quantity=4),
            _line(id=2, bill_id=2, quantity=2),
            _line(id=3, bill_id=3, brand_code="APL", brand_name="Apollo", pattern="Amazer", quantity=2),
        ],
    )
    profile = _profile(session)
    assert profile["brand_preferences"][0] == {
        "brand_code": "MRF",
        "brand_name": "MRF",
        "quantity": 6,
        "bill_count": 2,
    }
    assert profile["repeat_purchases"] == [
        {
            "brand_code": "MRF",
            "brand_name": "MRF",
            "pattern": "ZLX",
            "size": "185/65 R15",
            "quantity": 6,
            "bill_count": 2,
        }
    ]
    assert profile["patterns"][0] == {"pattern": "ZLX", "quantity": 6}


def test_free_and_paid_services_are_counted_separately() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[_bill(id=1), _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 2, 1), service_only=True, tyre_count=0)],
        lines=[_line()],
        services=[
            _service(id=1, bill_id=1, name="Alignment", free=True),
            _service(id=2, bill_id=2, name="Alignment", free=False),
            _service(id=3, bill_id=2, name="Balancing", free=True),
        ],
    )
    profile = _profile(session)
    assert profile["service_history"] == [
        {
            "name": "Alignment",
            "service_entries": 2,
            "free_service_entries": 1,
            "paid_service_entries": 1,
            "count_basis": "service_lines",
        },
        {
            "name": "Balancing",
            "service_entries": 1,
            "free_service_entries": 1,
            "paid_service_entries": 0,
            "count_basis": "service_lines",
        },
    ]


def test_latest_tyre_purchase_comes_from_the_newest_tyre_bill() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[
            _bill(id=1, number="INV/25-26/0001", bill_date=date(2025, 1, 1), tyre_count=4),
            _bill(id=3, number="INV/26-27/0300", bill_date=date(2026, 9, 1), service_only=True, tyre_count=0),
            _bill(id=2, number="INV/26-27/0200", bill_date=date(2026, 8, 2), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, quantity=4),
            _line(id=2, bill_id=2, brand_code="CEAT", brand_name="CEAT", pattern="SecuraDrive", size="195/55 R16", quantity=2),
        ],
    )
    profile = _profile(session)
    assert profile["latest_tyre_purchase"] == {
        "invoice_number": "INV/26-27/0200",
        "bill_date": "2026-08-02",
        "brand_code": "CEAT",
        "brand_name": "CEAT",
        "pattern": "SecuraDrive",
        "size": "195/55 R16",
        "quantity": 2,
        "line_id": 2,
        "product_id": 7,
    }
    assert profile["latest_tyre_purchases"] == [profile["latest_tyre_purchase"]]


def test_customer_from_another_workshop_is_rejected() -> None:
    session = FakeSession(customers=[_customer(dealer_setup_id=2)])
    with pytest.raises(AuthFailure) as caught:
        _profile(session, workshop_id=1)
    assert caught.value.status_code == 404
    assert caught.value.detail == "Customer not found."


def test_missing_optional_fields_and_blank_snapshots_are_preserved() -> None:
    session = FakeSession(
        customers=[_customer(source_customer_id=None, mobile=None)],
        vehicles=[_vehicle(model="", size="", odometer=None)],
        bills=[_bill()],
        lines=[_line(brand_code="", brand_name="", pattern="", size="")],
    )
    profile = _profile(session)
    assert profile["customer"]["source_customer_id"] is None
    assert profile["vehicles"][0]["size"] is None
    assert profile["vehicles"][0]["model"] is None
    assert profile["brand_preferences"] == [
        {"brand_code": "", "brand_name": "", "quantity": 2, "bill_count": 1}
    ]
    assert profile["latest_tyre_purchase"]["pattern"] == ""
    assert profile["latest_tyre_purchase"]["size"] == ""
    assert profile["latest_tyre_purchases"][0]["brand_name"] == ""


def test_single_bill_frequency_has_a_zero_day_span() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[_bill(bill_date=date(2026, 4, 8))],
        lines=[_line()],
    )
    profile = _profile(session)
    assert profile["purchase_frequency"] == {"bill_count": 1, "span_days": 0}
    assert profile["purchase_summary"]["first_bill_date"] == "2026-04-08"
    assert profile["purchase_summary"]["latest_bill_date"] == "2026-04-08"


def test_zero_bill_frequency_has_a_zero_day_span() -> None:
    session = FakeSession(customers=[_customer()])
    profile = _profile(session)
    assert profile["purchase_frequency"] == {"bill_count": 0, "span_days": 0}


def _brand(brand_id: int, code: str, name: str) -> CatalogueBrand:
    return CatalogueBrand(id=brand_id, dealer_setup_id=1, code=code, name=name, color="#000000")


def _size(size_id: int, label: str) -> TyreSize:
    return TyreSize(id=size_id, dealer_setup_id=1, label=label, required_load=88, required_speed="H")


def _product(**overrides: object) -> Product:
    values = {
        "id": 7,
        "dealer_setup_id": 1,
        "brand_id": 1,
        "size_id": 1,
        "pattern": "ZLX",
        "pattern_key": "zlx",
        "load_index": 88,
        "speed_rating": "H",
        "gst_code": "car",
        "selling_price": 6500,
        "invoice_price": 5000,
        "is_active": True,
    }
    values.update(overrides)
    return Product(**values)


def _lot(product_id: int, quantity: int, lot_id: int = 1) -> StockLot:
    return StockLot(
        id=lot_id,
        dealer_setup_id=1,
        product_id=product_id,
        location_id=1,
        source="opening",
        quantity_received=max(quantity, 1),
        quantity_unsold=quantity,
        unit_cost=4000,
    )


def _location() -> Location:
    return Location(
        id=1,
        dealer_setup_id=1,
        code="SHOP",
        name="Shop",
        location_type="store",
        is_main=True,
        is_active=True,
    )


def _rule(**overrides: object) -> FreeServiceRule:
    values = {
        "id": 1,
        "dealer_setup_id": 1,
        "min_tyres": 4,
        "follow_up_days": 30,
        "services": ["Alignment", "Balancing"],
    }
    values.update(overrides)
    return FreeServiceRule(**values)


def _service_price(name: str, price_id: int) -> ServicePrice:
    return ServicePrice(
        id=price_id,
        dealer_setup_id=1,
        name=name,
        unit="each",
        by_class=False,
        flat_price=400,
        hatch=400,
        sedan=400,
        muv=400,
        suv=400,
    )


def _shop(**overrides: object) -> FakeSession:
    values = {
        "customers": [_customer()],
        "brands": [_brand(1, "MRF", "MRF"), _brand(2, "APL", "Apollo"), _brand(3, "BS", "Bridgestone")],
        "sizes": [_size(1, "185/65 R15"), _size(2, "195/55 R16")],
        "locations": [_location()],
        "rules": [_rule()],
        "service_prices": [_service_price(name, index) for index, name in enumerate(_BILL_SERVICES, start=1)],
        "products": [
            _product(),
            _product(id=8, brand_id=2, pattern="Amazer", pattern_key="amazer", selling_price=5200),
            _product(id=9, brand_id=3, pattern="Turanza", pattern_key="turanza", selling_price=7100),
        ],
        "lots": [_lot(7, 4, 1), _lot(8, 3, 2), _lot(9, 2, 3)],
    }
    values.update(overrides)
    return FakeSession(**values)


def _insights(session: FakeSession, **kwargs: object) -> dict:
    return customer_purchase_insights(session, _actor(), 20, today=date(2026, 12, 21), **kwargs)


def test_latest_invoice_returns_every_tyre_line() -> None:
    session = FakeSession(
        customers=[_customer()],
        bills=[_bill(id=2, number="INV/26-27/0200", bill_date=date(2026, 8, 2), tyre_count=4)],
        lines=[
            _line(id=2, bill_id=2, quantity=2),
            _line(id=3, bill_id=2, brand_code="APL", brand_name="Apollo", pattern="Amazer", quantity=2, product_id=8),
        ],
    )
    profile = _profile(session)
    assert [row["line_id"] for row in profile["latest_tyre_purchases"]] == [2, 3]
    assert profile["latest_tyre_purchase"]["line_id"] == 2


def test_single_brand_purchase_is_worded_as_a_recorded_purchase() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
    )
    result = _insights(session)
    brand = next(item for item in result["insights"] if item["id"] == "most-purchased-brand")
    assert brand["kind"] == "recorded_purchase"
    assert "Recorded purchase" in brand["text"]
    assert "preference" not in brand["text"].lower()
    assert brand["evidence"] == [{"invoice_number": "INV/26-27/0001", "bill_date": "2026-06-01"}]


def test_repeated_brand_is_reported_as_a_repeat_pattern() -> None:
    session = _shop(
        bills=[
            _bill(id=1, bill_date=date(2026, 1, 10), tyre_count=4),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[_line(id=1, bill_id=1, quantity=4), _line(id=2, bill_id=2, quantity=2)],
    )
    result = _insights(session)
    brand = next(item for item in result["insights"] if item["id"] == "most-purchased-brand")
    assert brand["kind"] == "repeat_pattern"
    assert "MRF" in brand["text"]
    assert len(brand["evidence"]) == 2


def test_repeated_exact_product_is_recommended_first() -> None:
    session = _shop(
        bills=[
            _bill(id=1, bill_date=date(2026, 1, 10), tyre_count=4),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[_line(id=1, bill_id=1, quantity=4), _line(id=2, bill_id=2, quantity=2)],
    )
    result = _insights(session)
    first = result["product_recommendations"][0]
    assert first["product_id"] == 7
    assert first["basis"] == "previous_product"
    assert first["stock"] == 4
    assert first["selling"] == 6500.0
    assert first["evidence"]


def test_selected_size_overrides_historical_size() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(size="185/65 R15")],
        products=[
            _product(),
            _product(id=11, size_id=2, pattern="SecuraDrive", pattern_key="securadrive", selling_price=8000),
        ],
        lots=[_lot(7, 4, 1), _lot(11, 5, 2)],
    )
    result = _insights(session, size="195/55 R16")
    assert result["size_choice"]["size"] == "195/55 R16"
    assert result["size_choice"]["source"] == "selected_size"
    assert result["product_recommendations"]
    assert all(item["size"] == "195/55 R16" for item in result["product_recommendations"])
    assert all(item["product_id"] != 7 for item in result["product_recommendations"])


def test_selected_vehicle_uses_that_vehicle_history_only() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key="KL99SY0020", size=""),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key="KL99SY0021", size=""),
        ],
        bills=[
            _bill(id=1, vehicle_no="KL 99 SY 0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, size="185/65 R15"),
            _line(id=2, bill_id=2, size="195/55 R16", product_id=11, brand_code="CEAT", brand_name="CEAT", pattern="SecuraDrive"),
        ],
        products=[
            _product(),
            _product(id=11, brand_id=1, size_id=2, pattern="SecuraDrive", pattern_key="securadrive", selling_price=8000),
        ],
        lots=[_lot(7, 4, 1), _lot(11, 5, 2)],
    )
    result = _insights(session, vehicle_no="KL 99 SY 0020")
    assert result["size_choice"]["size"] == "185/65 R15"
    assert result["size_choice"]["source"] == "selected_vehicle_history"
    assert "KL 99 SY 0020" in result["size_choice"]["reason"]
    assert all(item["size"] == "185/65 R15" for item in result["product_recommendations"])


def test_out_of_stock_preferred_product_is_unavailable_not_recommended() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
        lots=[_lot(7, 0, 1), _lot(8, 3, 2)],
    )
    result = _insights(session)
    assert all(item["product_id"] != 7 for item in result["product_recommendations"])
    unavailable = result["unavailable_preferred_products"]
    assert unavailable[0]["product_id"] == 7
    assert unavailable[0]["stock"] == 0
    assert unavailable[0]["available"] is False


def test_inactive_product_is_excluded_from_recommendations() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
        products=[_product(is_active=False), _product(id=8, brand_id=2, pattern="Amazer", pattern_key="amazer")],
        lots=[_lot(7, 4, 1), _lot(8, 3, 2)],
    )
    result = _insights(session)
    assert all(item["product_id"] != 7 for item in result["product_recommendations"])
    assert any(item["product_id"] == 8 and item["basis"] == "catalogue_match" for item in result["product_recommendations"])


def test_catalogue_only_match_is_labeled() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(product_id=99, brand_code="CEAT", brand_name="CEAT", pattern="OldPattern")],
    )
    result = _insights(session)
    assert result["product_recommendations"]
    assert all(item["basis"] == "catalogue_match" for item in result["product_recommendations"])
    assert "Catalogue match" in result["product_recommendations"][0]["reason"]


def test_missing_catalogue_match_returns_no_products() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(size="145/80 R13")],
        products=[],
        lots=[],
    )
    result = _insights(session)
    assert result["product_recommendations"] == []
    assert result["unavailable_preferred_products"] == []


def test_free_alignment_inside_follow_up_window() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
    )
    result = _insights(session)
    alignment = next(item for item in result["service_recommendations"] if item["name"] == "Alignment")
    assert alignment["charge"] == "conditional"
    assert alignment["category"] == "follow_up_eligible"
    assert alignment["basis"] == "free_service_rule"
    assert alignment["facts"]["final_charge"] == "determined_by_billing"
    assert alignment["evidence"] == [
        {
            "invoice_number": "INV/26-27/0001",
            "bill_date": "2026-12-01",
            "supports": "follow_up_source_tyre_bill",
        }
    ]


def test_expired_follow_up_window_does_not_call_alignment_free() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 10, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
        services=[_service(bill_id=1, name="Alignment", free=True, free_reason="With 4 tyres")],
    )
    result = _insights(session)
    alignment = next(item for item in result["service_recommendations"] if item["name"] == "Alignment")
    assert alignment["charge"] != "free"
    assert alignment["charge"] != "conditional"
    assert alignment["category"] == "historical"
    assert alignment["basis"] != "free_service_rule"


def test_used_free_follow_up_is_not_offered_again_as_free() -> None:
    session = _shop(
        bills=[
            _bill(id=1, bill_date=date(2026, 12, 1), tyre_count=4),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 12, 10), service_only=True, tyre_count=0),
        ],
        lines=[_line(bill_id=1, quantity=4)],
        services=[_service(id=2, bill_id=2, name="Alignment", free=True, free_reason="With 4 tyres")],
    )
    result = _insights(session)
    alignment = next(item for item in result["service_recommendations"] if item["name"] == "Alignment")
    assert alignment["charge"] != "free"
    assert alignment["category"] == "historical"


def test_bridgestone_nitrogen_is_free_only_with_the_bridgestone_rule() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(product_id=9, brand_code="BS", brand_name="Bridgestone", pattern="Turanza")],
        services=[_service(name="Nitrogen", free=True, free_reason="Bridgestone")],
    )
    result = _insights(session)
    nitrogen = next(item for item in result["service_recommendations"] if item["name"] == "Nitrogen")
    assert nitrogen["charge"] == "conditional"
    assert nitrogen["category"] == "billing_determined"
    assert nitrogen["basis"] == "bridgestone_rule"
    assert "actual bill" in nitrogen["reason"]
    assert "BS" in nitrogen["reason"]
    assert nitrogen["evidence"] == []


def test_counter_recommendations_omit_cost_and_margin() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
    )
    counter = _actor()
    counter.role = "counter"
    result = customer_purchase_insights(session, counter, 20, today=date(2026, 12, 21))
    assert result["product_recommendations"]
    for item in result["product_recommendations"] + result["unavailable_preferred_products"]:
        assert "invoice" not in item
        assert "invoice_price" not in item
        assert "cost" not in item
        assert "margin" not in item
        assert "selling" in item


def test_incomplete_history_does_not_invent_a_brand_preference() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(brand_code="", brand_name="", pattern="", size="")],
    )
    result = _insights(session)
    brand = next(item for item in result["insights"] if item["id"] == "most-purchased-brand")
    assert brand["kind"] == "recorded_purchase"
    assert "Recorded purchase" in brand["text"]
    assert "no brand" in brand["text"].lower()
    assert result["product_recommendations"] == []


def test_bridgestone_recommendation_does_not_mark_nitrogen_free() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(product_id=9, brand_code="BS", brand_name="Bridgestone", pattern="Turanza")],
    )
    result = _insights(session)
    assert any(item["brand_code"] == "BS" for item in result["product_recommendations"])
    nitrogen = next(item for item in result["service_recommendations"] if item["name"] == "Nitrogen")
    assert nitrogen["charge"] != "free"
    assert nitrogen["category"] == "billing_determined"


def test_nitrogen_is_conditional_on_the_actual_bill_containing_bridgestone() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
    )
    result = _insights(session)
    nitrogen = next(item for item in result["service_recommendations"] if item["name"] == "Nitrogen")
    assert nitrogen["charge"] == "conditional"
    assert nitrogen["facts"]["requires_brand_code_on_bill"] == "BS"
    assert nitrogen["facts"]["final_charge"] == "determined_by_billing"
    assert "actual bill" in nitrogen["reason"]
    assert "billing determines the final charge" in nitrogen["reason"].lower()
    assert nitrogen["evidence"] == []


def test_follow_up_eligibility_does_not_mark_alignment_or_balancing_free() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
    )
    result = _insights(session)
    for name in ("Alignment", "Balancing"):
        row = next(item for item in result["service_recommendations"] if item["name"] == name)
        assert row["charge"] != "free"
        assert row["charge"] == "conditional"
        assert row["category"] == "follow_up_eligible"
        assert row["facts"]["follow_up_eligible"] is True
        assert row["facts"]["minimum_tyre_rule"] == "separate"
        assert "actual bill" in row["reason"]
        assert "minimum-tyre" in row["reason"]


def test_explicit_paid_service_choice_is_not_overridden() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
    )
    result = _insights(session)
    alignment = next(item for item in result["service_recommendations"] if item["name"] == "Alignment")
    assert alignment["charge"] != "free"
    assert alignment["facts"]["explicit_paid_choice_preserved"] is True
    assert "explicit paid-service choice" in alignment["reason"]
    assert "does not override" in alignment["reason"]


def test_selected_vehicle_restricts_size_and_product_history() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key="KL99SY0020", size=""),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key="KL99SY0021", size=""),
        ],
        bills=[
            _bill(id=1, vehicle_no="KL 99 SY 0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, product_id=7, size="185/65 R15"),
            _line(
                id=2,
                bill_id=2,
                product_id=8,
                brand_code="APL",
                brand_name="Apollo",
                pattern="Amazer",
                size="185/65 R15",
            ),
        ],
    )
    result = _insights(session, vehicle_no="KL 99 SY 0020")
    assert result["size_choice"]["size"] == "185/65 R15"
    assert result["size_choice"]["source"] == "selected_vehicle_history"
    recommended = {item["product_id"]: item for item in result["product_recommendations"]}
    assert recommended[7]["basis"] == "previous_product"
    assert recommended[8]["basis"] == "catalogue_match"
    assert recommended[8]["evidence"] == []
    assert recommended[7]["evidence"] == [{"invoice_number": "INV/26-27/0001", "bill_date": "2026-01-10"}]


def test_conflicting_vehicle_sizes_without_selection_choose_no_size() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key="KL99SY0020", size="185/65 R15"),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key="KL99SY0021", size="195/55 R16"),
        ],
        bills=[
            _bill(id=1, vehicle_no="KL 99 SY 0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, size="185/65 R15"),
            _line(id=2, bill_id=2, product_id=11, size="195/55 R16", pattern="SecuraDrive"),
        ],
        products=[
            _product(),
            _product(id=11, size_id=2, pattern="SecuraDrive", pattern_key="securadrive", selling_price=8000),
        ],
        lots=[_lot(7, 4, 1), _lot(11, 5, 2)],
    )
    result = _insights(session)
    assert result["size_choice"]["size"] is None
    assert result["size_choice"]["source"] == "none"
    assert "vehicle or size" in result["size_choice"]["reason"]
    assert result["product_recommendations"] == []
    insight = next(item for item in result["insights"] if item["id"] == "multiple-vehicles")
    assert "not assumed for the others" not in insight["text"]
    assert "vehicle or size" in insight["text"]


def test_one_shared_historical_size_is_used_as_fallback() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key="KL99SY0020", size="185/65 R15"),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key="KL99SY0021", size="185/65 R15"),
        ],
        bills=[
            _bill(id=1, vehicle_no="KL 99 SY 0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, size="185/65 R15"),
            _line(id=2, bill_id=2, size="185/65 R15"),
        ],
    )
    result = _insights(session)
    assert result["size_choice"]["size"] == "185/65 R15"
    assert result["size_choice"]["source"] == "shared_historical_size"
    assert result["product_recommendations"]
    assert all(item["size"] == "185/65 R15" for item in result["product_recommendations"])


def test_registration_normalization_follows_reg_key() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key=_reg_key("KL 99 SY 0020"), size=""),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key=_reg_key("KL 99 SY 0021"), size=""),
        ],
        bills=[
            _bill(id=1, vehicle_no="kl99sy0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, size="185/65 R15"),
            _line(id=2, bill_id=2, product_id=11, size="195/55 R16", pattern="SecuraDrive"),
        ],
        products=[
            _product(),
            _product(id=11, size_id=2, pattern="SecuraDrive", pattern_key="securadrive", selling_price=8000),
        ],
        lots=[_lot(7, 4, 1), _lot(11, 5, 2)],
    )
    result = _insights(session, vehicle_no="KL99SY0020")
    assert _reg_key("KL99SY0020") == _reg_key("kl 99 sy 0020")
    assert result["size_choice"]["size"] == "185/65 R15"
    assert result["size_choice"]["source"] == "selected_vehicle_history"
    assert all(item["size"] == "185/65 R15" for item in result["product_recommendations"])
    assert all(item["product_id"] != 11 for item in result["product_recommendations"])


def test_services_missing_from_workshop_price_list_are_excluded() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
        service_prices=[_service_price("Alignment", 1), _service_price("Rotation", 2)],
        rules=[_rule(services=["Alignment", "Balancing", "Not a workshop service"])],
    )
    result = _insights(session)
    names = [item["name"] for item in result["service_recommendations"]]
    assert "Alignment" in names
    assert "Balancing" not in names
    assert "Nitrogen" not in names
    assert "Not a workshop service" not in names
    assert "Rotation" not in names


def test_nitrogen_is_not_duplicated_when_it_is_also_a_rule_service() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(product_id=9, brand_code="BS", brand_name="Bridgestone", pattern="Turanza", quantity=4)],
        rules=[_rule(services=["Alignment", "Balancing", "Nitrogen"])],
    )
    result = _insights(session)
    nitrogen_rows = [item for item in result["service_recommendations"] if item["name"] == "Nitrogen"]
    assert len(nitrogen_rows) == 1
    assert nitrogen_rows[0]["charge"] != "free"


def test_repeat_purchase_evidence_uses_the_complete_grouping_fields() -> None:
    session = _shop(
        bills=[
            _bill(id=1, bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", bill_date=date(2026, 3, 10), tyre_count=2),
            _bill(id=3, number="INV/26-27/0003", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1),
            _line(id=2, bill_id=2),
            _line(id=3, bill_id=3, brand_name="MRF India"),
        ],
    )
    profile = _profile(session)
    assert profile["repeat_purchases"] == [
        {
            "brand_code": "MRF",
            "brand_name": "MRF",
            "pattern": "ZLX",
            "size": "185/65 R15",
            "quantity": 4,
            "bill_count": 2,
        }
    ]
    result = _insights(session)
    repeat = next(item for item in result["insights"] if item["id"] == "repeat-purchase-1")
    assert [row["invoice_number"] for row in repeat["evidence"]] == ["INV/26-27/0002", "INV/26-27/0001"]
    assert all(row["invoice_number"] != "INV/26-27/0003" for row in repeat["evidence"])


def test_follow_up_evidence_does_not_claim_the_source_invoice_proves_unused() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 12, 1), tyre_count=4)],
        lines=[_line(quantity=4)],
    )
    result = _insights(session)
    alignment = next(item for item in result["service_recommendations"] if item["name"] == "Alignment")
    assert alignment["evidence"] == [
        {
            "invoice_number": "INV/26-27/0001",
            "bill_date": "2026-12-01",
            "supports": "follow_up_source_tyre_bill",
        }
    ]
    assert alignment["facts"]["source_invoice_proves_unused"] is False
    assert "does not by itself prove" in alignment["reason"]
    assert "has not been used" not in alignment["reason"]
