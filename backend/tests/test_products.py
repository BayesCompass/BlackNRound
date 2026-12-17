"""Product catalogue, prices, discounts, schemes, GST, and service rates."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, User, UserLocation, UserSession
from app.models.products import (
    BrandDiscount,
    CatalogueBrand,
    FreeServiceRule,
    GstCategory,
    GstRateHistory,
    PriceVersion,
    Product,
    Scheme,
    ServicePrice,
    TyreSize,
)
from app.models.setup import DealerSetup
from app.services.product_cost import landing_cost

_OWNER = "9000000501"
_MANAGER = "9000000502"
_COUNTER = "9000000503"
_ACCOUNTS = "9000000504"
_PASSWORD = "products-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)


def _reset() -> None:
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        for table in (
            "stock_movements",
            "stock_lots",
            "supplier_payments",
            "supplier_credit_notes",
            "purchase_lines",
            "purchase_invoices",
            "cash_expenses",
        ):
            db.execute(text(f"DELETE FROM {table}"))
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        db.query(GstRateHistory).delete(synchronize_session=False)
        db.query(BrandDiscount).delete(synchronize_session=False)
        db.query(Product).delete(synchronize_session=False)
        db.query(PriceVersion).delete(synchronize_session=False)
        db.query(Scheme).delete(synchronize_session=False)
        db.query(ServicePrice).delete(synchronize_session=False)
        db.query(FreeServiceRule).delete(synchronize_session=False)
        db.query(TyreSize).delete(synchronize_session=False)
        db.query(CatalogueBrand).delete(synchronize_session=False)
        db.query(GstCategory).delete(synchronize_session=False)
        if ids:
            db.query(ActivityLog).filter(
                (ActivityLog.actor_user_id.in_(ids)) | (ActivityLog.subject_user_id.in_(ids))
            ).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserLocation).filter(UserLocation.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
    finally:
        db.close()


def _client(role: str, mobile: str) -> TestClient:
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        db.add(
            User(
                dealer_setup_id=dealer_id,
                name=f"Products {role}",
                mobile=mobile,
                role=role,
                password_hash=digest,
                is_active=True,
                all_locations=True,
                must_change_password=False,
            )
        )
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    signed_in = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return client


def _product_body(**overrides: object) -> dict:
    body = {
        "brand_code": "MRF",
        "size": "185/65 R15",
        "pattern": "ZLX",
        "load_index": 88,
        "speed_rating": "H",
        "gst_code": "car",
        "invoice": 5000,
        "rsp": 7000,
        "selling": 6500,
    }
    body.update(overrides)
    return body


def test_landing_cost_matches_the_reference_formula() -> None:
    today = date(2026, 12, 16)
    plain = landing_cost(
        product_id=1,
        size="185/65 R15",
        invoice=5000,
        selling=6500,
        incentive=100,
        incentive_on_bill=False,
        discounts=[{"kind": "trade", "name": "Trade discount", "mode": "on", "value": 10, "unit": "%", "applies_to": "All SKUs", "get_count": 1, "starts_on": None, "ends_on": None}],
        today=today,
    )
    assert plain["bill"] == 4500
    assert plain["true_nlc"] == 4400
    assert round(plain["true_margin"], 2) == 2100
    free = landing_cost(
        product_id=1,
        size="215/60 R16",
        invoice=1000,
        selling=1500,
        incentive=0,
        incentive_on_bill=False,
        discounts=[{"kind": "fg", "name": "Free goods", "mode": "on", "value": 10, "unit": "Buy N get M", "applies_to": '16" and above', "get_count": 1, "starts_on": None, "ends_on": None}],
        today=today,
    )
    assert round(free["bill"], 2) == round(1000 * (10 / 11), 2)
    skipped = landing_cost(
        product_id=1,
        size="185/65 R15",
        invoice=1000,
        selling=1200,
        incentive=0,
        incentive_on_bill=False,
        discounts=[{"kind": "trade", "name": "Trade discount", "mode": "on", "value": 10, "unit": "%", "applies_to": "All SKUs", "get_count": 1, "starts_on": None, "ends_on": today - timedelta(days=1)}],
        today=today,
    )
    assert skipped["true_nlc"] == 1000


def test_catalogue_starts_without_sample_tyres() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        loaded = owner.get("/api/v1/products/catalogue")
        assert loaded.status_code == 200, loaded.text
        body = loaded.json()
        assert body["products"] == []
        assert body["schemes"] == []
        assert len(body["brands"]) == 8
        assert len(body["gst"]) == 10
        assert body["see_cost"] is True
        assert body["can_change_prices"] is True
        trade = next(row for row in body["discounts"] if row["kind"] == "trade" and row["brand_code"] == "MRF")
        assert trade["value"] == 0
        alignment = next(row for row in body["services"] if row["name"] == "Alignment")
        assert alignment["hatch"] == 450
        assert alignment["suv"] == 750
        assert body["free_rule"]["min_tyres"] == 4
        assert body["free_rule"]["services"] == ["Alignment", "Balancing"]
        assert "stock_lots" not in body
    finally:
        _reset()


def test_create_edit_persist_and_reject_duplicates() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        missing = owner.post("/api/v1/products", json=_product_body(pattern="  "))
        assert missing.status_code == 422
        assert missing.json()["detail"] == "Fill in pattern, load index and the three prices."
        zero = owner.post("/api/v1/products", json=_product_body(invoice=0))
        assert zero.status_code == 422
        assert zero.json()["detail"] == "Fill in pattern, load index and the three prices."
        service = owner.post("/api/v1/products", json=_product_body(gst_code="svc"))
        assert service.status_code == 422
        assert "own lines" in service.json()["detail"]
        blank_size = owner.post("/api/v1/products", json=_product_body(size=" "))
        assert blank_size.status_code == 422
        assert "185/65 R15" in blank_size.json()["detail"]
        created = owner.post("/api/v1/products", json=_product_body())
        assert created.status_code == 201, created.text
        assert created.json()["message"].startswith("Added MRF ZLX 185/65 R15.")
        product = created.json()["products"][0]
        assert product["added_by_shop"] is True
        assert product["invoice"] == 5000
        assert product["stock"] == 0
        assert product["sold_90"] == 0
        assert created.json()["versions"][0]["file_name"] == "Entered in the shop"
        duplicate = owner.post("/api/v1/products", json=_product_body(pattern="zlx"))
        assert duplicate.status_code == 409
        assert duplicate.json()["detail"] == "This product is already in the catalogue."
        edited = owner.patch(f"/api/v1/products/{product['id']}/prices", json={"selling": 6400})
        assert edited.status_code == 200, edited.text
        assert edited.json()["message"] == "Saved. The price grid is updated."
        assert edited.json()["products"][0]["selling"] == 6400
        missing_product = owner.patch("/api/v1/products/999999/prices", json={"selling": 1})
        assert missing_product.status_code == 404
        again = TestClient(app)
        assert again.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD}).status_code == 200
        loaded = again.get("/api/v1/products/catalogue")
        assert loaded.status_code == 200
        assert loaded.json()["products"][0]["pattern"] == "ZLX"
        assert loaded.json()["products"][0]["selling"] == 6400
    finally:
        _reset()


def test_discounts_change_landing_cost_and_schemes_stay_at_zero() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        created = owner.post("/api/v1/products", json=_product_body())
        assert created.status_code == 201, created.text
        product_id = created.json()["products"][0]["id"]
        rows = [row for row in created.json()["discounts"] if row["brand_code"] == "MRF" and row["kind"] != "pd"]
        trade = next(row for row in rows if row["kind"] == "trade")
        payload = [
            {
                "id": row["id"],
                "mode": "on" if row["id"] == trade["id"] else row["mode"],
                "value": 10 if row["id"] == trade["id"] else row["value"],
                "applies_to": row["applies_to"],
                "get_count": row["get_count"],
            }
            for row in rows
        ]
        partial = owner.put("/api/v1/products/brands/MRF/discounts", json={"rows": payload[:1]})
        assert partial.status_code == 422
        saved = owner.put("/api/v1/products/brands/MRF/discounts", json={"rows": payload})
        assert saved.status_code == 200, saved.text
        cost = saved.json()["products"][0]["cost"]
        assert cost["bill"] == 4500
        assert cost["true_nlc"] == 4500
        empty = owner.post(
            "/api/v1/products/discounts",
            json={"brand_code": "MRF", "name": "Push", "applies_to": f"sku:{product_id}", "amount": 0, "unit": "₹/tyre", "mode": "After bill"},
        )
        assert empty.status_code == 422
        assert empty.json()["detail"] == "Enter the discount amount."
        added = owner.post(
            "/api/v1/products/discounts",
            json={"brand_code": "MRF", "name": "Month-end push", "applies_to": f"sku:{product_id}", "amount": 150, "unit": "₹/tyre", "mode": "After bill"},
        )
        assert added.status_code == 201, added.text
        assert added.json()["products"][0]["cost"]["true_nlc"] == 4350
        assert added.json()["message"] == "Product discount added. The price grid is updated."
        bare = owner.post("/api/v1/products/schemes", json={"brand_code": "MRF", "target_type": "Tyres", "benefit": "₹ per tyre"})
        assert bare.status_code == 422
        assert bare.json()["detail"] == "Add a target and both dates to save the scheme."
        scheme = owner.post(
            "/api/v1/products/schemes",
            json={
                "brand_code": "MRF",
                "name": "Diwali volume push",
                "starts_on": "2026-11-01",
                "ends_on": "2026-12-31",
                "target_type": "Tyres",
                "target": 300,
                "benefit": "₹ per tyre",
                "benefit_value": 120,
                "gift": "",
                "last_year_achieved": 0,
            },
        )
        assert scheme.status_code == 201, scheme.text
        assert scheme.json()["message"] == "Scheme saved. Progress tracks from inward."
        saved_scheme = scheme.json()["schemes"][0]
        assert saved_scheme["achieved"] == 0
        assert saved_scheme["progress"] == 0
        assert saved_scheme["received"] == 0
        services = scheme.json()["services"]
        rule = scheme.json()["free_rule"]
        for row in services:
            if row["name"] == "Balancing":
                row["flat_price"] = 80
        updated = owner.put("/api/v1/products/services", json={"services": services, "free_rule": {**rule, "follow_up_days": 21}})
        assert updated.status_code == 200, updated.text
        balancing = next(row for row in updated.json()["services"] if row["name"] == "Balancing")
        assert balancing["flat_price"] == 80
        assert updated.json()["free_rule"]["follow_up_days"] == 21
    finally:
        _reset()


def test_roles_hide_cost_and_split_gst_from_prices() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    manager = _client("manager", _MANAGER)
    accounts = _client("accounts", _ACCOUNTS)
    counter = _client("counter", _COUNTER)
    try:
        created = owner.post("/api/v1/products", json=_product_body())
        assert created.status_code == 201, created.text
        opened = accounts.get("/api/v1/products/catalogue")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["see_cost"] is False
        assert body["can_change_prices"] is False
        assert body["can_edit_gst"] is True
        product = body["products"][0]
        assert "invoice" not in product
        assert "rsp" not in product
        assert "incentive" not in product
        assert "cost" not in product
        assert product["selling"] == 6500
        assert product["mrp_incl"] == round(7000 * 1.18)
        refused = accounts.post("/api/v1/products", json=_product_body(pattern="Other"))
        assert refused.status_code == 403
        priced = accounts.patch(f"/api/v1/products/{created.json()['products'][0]['id']}/prices", json={"selling": 1})
        assert priced.status_code == 403
        manager_gst = manager.patch("/api/v1/products/gst/car", json={"rate": 12, "hsn": "4011 10", "effective_from": "1 Jan 2027"})
        assert manager_gst.status_code == 403
        bad_gst = accounts.patch("/api/v1/products/gst/car", json={"rate": 41, "hsn": "", "effective_from": ""})
        assert bad_gst.status_code == 422
        assert bad_gst.json()["detail"] == "Enter a GST % and the HSN / SAC code."
        changed = accounts.patch("/api/v1/products/gst/car", json={"rate": 12, "hsn": "4011 10", "effective_from": "1 Jan 2027"})
        assert changed.status_code == 200, changed.text
        assert "GST 12% from 1 Jan 2027" in changed.json()["message"]
        assert changed.json()["gst_history"][0]["rate"] == 18
        owner_view = owner.get("/api/v1/products/catalogue")
        assert owner_view.json()["products"][0]["gst_rate"] == 12
        assert manager.post("/api/v1/products", json=_product_body(pattern="Primacy", size="205/55 R16")).status_code == 201
        assert counter.get("/api/v1/products/catalogue").status_code == 403
        assert counter.post("/api/v1/products", json=_product_body(pattern="Blocked")).status_code == 403
    finally:
        _reset()
