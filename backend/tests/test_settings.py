"""Settings records: business details, GST filing, locations, suppliers, and the wizard."""

import base64

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, Location, User, UserLocation, UserSession
from app.models.inventory import StockLot, StockMovement
from app.models.products import Product
from app.models.settings import BusinessProfile, Supplier
from app.models.setup import DealerSetup
from app.models.orders import OpeningStockSubmission

_OWNER = "9000000401"
_MANAGER = "9000000402"
_COUNTER = "9000000403"
_ACCOUNTS = "9000000404"
_PASSWORD = "settings-pass-1"
_REPLACEMENT = "settings-pass-2"
_GSTIN = "32ABCDE1234F1Z5"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)


def _reset() -> None:
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        db.query(StockMovement).delete(synchronize_session=False)
        db.query(StockLot).delete(synchronize_session=False)
        db.query(OpeningStockSubmission).delete(synchronize_session=False)
        db.query(Product).delete(synchronize_session=False)
        db.query(Supplier).delete(synchronize_session=False)
        db.query(BusinessProfile).delete(synchronize_session=False)
        extra = [row.id for row in db.query(Location.id).filter(Location.code != "SHOP").all()]
        if extra:
            db.query(Location).filter(Location.supplies_location_id.in_(extra)).update(
                {Location.supplies_location_id: None},
                synchronize_session=False,
            )
            db.query(UserLocation).filter(UserLocation.location_id.in_(extra)).delete(synchronize_session=False)
            db.query(Location).filter(Location.id.in_(extra)).delete(synchronize_session=False)
        shop = db.query(Location).filter(Location.code == "SHOP").one_or_none()
        if shop is not None:
            shop.name = "Shop"
            shop.address = ""
            shop.distance_km = None
            shop.supplies_location_id = None
            shop.rent_amount = 0
            shop.power_amount = 0
            shop.staff_amount = 0
            shop.other_amount = 0
            shop.location_type = "store"
            shop.is_main = True
            shop.is_active = True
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


def _owner_client() -> TestClient:
    _reset()
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        db.add(
            User(
                dealer_setup_id=dealer_id,
                name="Settings Owner",
                mobile=_OWNER,
                role="owner",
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
    signed_in = client.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return client


def _business_body() -> dict[str, str]:
    return {
        "trade_name": "Keane Workshop",
        "legal_name": "Keane Workshop LLP",
        "gstin": _GSTIN,
        "phone": "9847012345",
        "email": "accounts@keane.example",
        "address": "12 Market Road, Kochi",
    }


def test_business_gst_and_logo_persist_for_the_owner() -> None:
    owner = _owner_client()
    try:
        saved = owner.put("/api/v1/settings/business", json=_business_body())
        assert saved.status_code == 200, saved.text
        assert saved.json()["message"] == "Business details saved."
        assert saved.json()["home_state"] == "Kerala"
        assert saved.json()["short_code"] == "KW"
        blank_address = owner.put(
            "/api/v1/settings/business",
            json={**_business_body(), "address": "", "legal_name": ""},
        )
        assert blank_address.status_code == 200, blank_address.text
        assert blank_address.json()["address"] == "12 Market Road, Kochi"
        assert blank_address.json()["legal_name"] == "Keane Workshop"
        bad = owner.put("/api/v1/settings/business", json={**_business_body(), "gstin": "12"})
        assert bad.status_code == 422
        assert "15 characters" in bad.json()["detail"]
        bad_shop_mail = owner.put("/api/v1/settings/business", json={**_business_body(), "email": "not-an-email"})
        assert bad_shop_mail.status_code == 422
        assert bad_shop_mail.json()["detail"] == "That email doesn’t look right."
        gst = owner.put(
            "/api/v1/settings/gst",
            json={"gst_filing": "Quarterly", "ca_name": "Meera", "ca_email": "ca@firm.com"},
        )
        assert gst.status_code == 200, gst.text
        assert gst.json()["message"] == "Saved. Reminders now follow quarterly filing."
        bad_mail = owner.put(
            "/api/v1/settings/gst",
            json={"gst_filing": "Monthly", "ca_name": "", "ca_email": "not-an-email"},
        )
        assert bad_mail.status_code == 422
        assert bad_mail.json()["detail"] == "That email doesn’t look right."
        logo = "data:image/png;base64," + base64.b64encode(b"png-bytes").decode()
        added = owner.put("/api/v1/settings/logo", json={"logo": logo})
        assert added.status_code == 200, added.text
        assert added.json()["message"] == "Logo added to the bill."
        huge = "data:image/png;base64," + base64.b64encode(b"x" * (400 * 1024 + 1)).decode()
        rejected = owner.put("/api/v1/settings/logo", json={"logo": huge})
        assert rejected.status_code == 422
        assert rejected.json()["detail"] == "Use a logo under 400 KB."
        removed = owner.delete("/api/v1/settings/logo")
        assert removed.status_code == 200
        assert removed.json()["logo"] is None
        again = TestClient(app)
        assert again.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD}).status_code == 200
        loaded = again.get("/api/v1/settings/business")
        assert loaded.status_code == 200
        assert loaded.json()["trade_name"] == "Keane Workshop"
        assert loaded.json()["gst_filing"] == "Quarterly"
        assert loaded.json()["ca_name"] == "Meera"
        assert loaded.json()["logo"] is None
    finally:
        _reset()


def test_location_costs_removal_and_supplier_rules() -> None:
    owner = _owner_client()
    try:
        missing = owner.post(
            "/api/v1/locations",
            json={"name": "", "location_type": "godown"},
        )
        assert missing.status_code == 422
        created = owner.post(
            "/api/v1/locations",
            json={
                "name": "Aluva",
                "location_type": "godown",
                "address": "NH 544",
                "distance_km": "6.5",
                "rent": 12000,
                "power": 0,
                "staff": 8000,
                "other": 0,
            },
        )
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["message"] == "Aluva added. Move stock there from inward or a transfer."
        assert body["distance_km"] == "6.5"
        assert body["rent"] == 12000
        assert body["is_main"] is False
        shop_id = next(item["id"] for item in owner.get("/api/v1/locations").json()["items"] if item["code"] == "SHOP")
        assert body["supplies_location_id"] == shop_id
        duplicate = owner.post("/api/v1/locations", json={"name": "aluva", "location_type": "store"})
        assert duplicate.status_code == 409
        assert duplicate.json()["detail"] == "A location with that name already exists."
        saved = owner.patch(
            f"/api/v1/locations/{body['id']}",
            json={"name": "Aluva Yard", "location_type": "godown", "address": "NH 544", "distance_km": "2.5", "rent": 10000, "power": 500, "staff": 0, "other": 0},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["message"].startswith("Saved. Stock and Tally now use")
        shop = owner.patch(f"/api/v1/locations/{shop_id}", json={"location_type": "godown"})
        assert shop.status_code == 409
        removed_shop = owner.delete(f"/api/v1/locations/{shop_id}")
        assert removed_shop.status_code == 409
        assert removed_shop.json()["detail"] == "The main store cannot be removed."
        removed = owner.delete(f"/api/v1/locations/{body['id']}")
        assert removed.status_code == 200
        assert removed.json()["message"] == "Aluva Yard removed."
        added = owner.post(
            "/api/v1/suppliers",
            json={"name": "MRF Depot", "gstin": "", "contact": "", "phone": "", "email": "", "credit_days": 30, "brands": ["MRF"]},
        )
        assert added.status_code == 201, added.text
        assert "add the GSTIN" in added.json()["message"]
        bad_gst = owner.post(
            "/api/v1/suppliers",
            json={"name": "Other Depot", "gstin": "NOPE", "credit_days": 10, "brands": []},
        )
        assert bad_gst.status_code == 422
        assert "15 characters" in bad_gst.json()["detail"]
        bad_email = owner.post(
            "/api/v1/suppliers",
            json={"name": "Mail Depot", "email": "not-an-email", "credit_days": 10, "brands": []},
        )
        assert bad_email.status_code == 422
        assert bad_email.json()["detail"] == "That email doesn’t look right."
        bad_days = owner.post(
            "/api/v1/suppliers",
            json={"name": "Days Depot", "credit_days": -1, "brands": []},
        )
        assert bad_days.status_code == 422
        assert "whole number" in bad_days.text
        bad_fraction = owner.post(
            "/api/v1/suppliers",
            json={"name": "Days Depot", "credit_days": 12.5, "brands": []},
        )
        assert bad_fraction.status_code == 422
        assert "whole number" in bad_fraction.text
        clash = owner.post(
            "/api/v1/suppliers",
            json={"name": "mrf depot", "gstin": _GSTIN, "credit_days": 15, "brands": ["APL"]},
        )
        assert clash.status_code == 409
        edited = owner.patch(
            f"/api/v1/suppliers/{added.json()['id']}",
            json={"name": "MRF Depot", "gstin": _GSTIN, "contact": "Anil", "phone": "9847000111", "email": "orders@mrf.example", "credit_days": 45, "brands": ["MRF", "APL"]},
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["home_state"] == "Kerala"
        assert edited.json()["message"] == "MRF Depot saved."
        listed = owner.get("/api/v1/suppliers")
        assert listed.status_code == 200
        assert listed.json()["items"][0]["credit_days"] == 45
    finally:
        _reset()


def test_roles_and_wizard() -> None:
    owner = _owner_client()
    try:
        digest = hash_password(_PASSWORD)
        db = SessionLocal()
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            for mobile, role, name in (
                (_MANAGER, "manager", "Mina"),
                (_COUNTER, "counter", "Ravi"),
                (_ACCOUNTS, "accounts", "Diya"),
            ):
                db.add(
                    User(
                        dealer_setup_id=dealer_id,
                        name=name,
                        mobile=mobile,
                        role=role,
                        password_hash=digest,
                        is_active=True,
                        all_locations=True,
                        must_change_password=True,
                    )
                )
            db.commit()
        finally:
            db.close()
        manager = TestClient(app)
        assert manager.post("/api/v1/auth/login", json={"mobile": _MANAGER, "password": _PASSWORD}).status_code == 200
        blocked = manager.get("/api/v1/suppliers")
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "password_change_required"
        assert manager.post(
            "/api/v1/auth/change-password",
            json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
        ).status_code == 200
        assert manager.get("/api/v1/settings/business").status_code == 403
        assert manager.post("/api/v1/locations", json={"name": "Yard", "location_type": "godown"}).status_code == 403
        created = manager.post(
            "/api/v1/suppliers",
            json={"name": "Apollo House", "gstin": _GSTIN, "credit_days": 21, "brands": ["APL"]},
        )
        assert created.status_code == 201, created.text
        accounts = TestClient(app)
        assert accounts.post("/api/v1/auth/login", json={"mobile": _ACCOUNTS, "password": _PASSWORD}).status_code == 200
        assert accounts.post(
            "/api/v1/auth/change-password",
            json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
        ).status_code == 200
        assert accounts.get("/api/v1/suppliers").status_code == 200
        assert accounts.put("/api/v1/settings/gst", json={"gst_filing": "Monthly", "ca_name": "", "ca_email": ""}).status_code == 403
        counter = TestClient(app)
        assert counter.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": _PASSWORD}).status_code == 200
        assert counter.post(
            "/api/v1/auth/change-password",
            json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
        ).status_code == 200
        assert counter.get("/api/v1/suppliers").status_code == 403
        assert counter.get("/api/v1/settings/business").status_code == 403
        stranger = TestClient(app)
        assert stranger.get("/api/v1/settings/business").status_code == 200
        assert stranger.post("/api/v1/suppliers", json={"name": "Nope"}).status_code != 401
        bad_wizard_mobile = owner.post(
            "/api/v1/settings/wizard",
            json={
                "trade_name": "North Shop",
                "gstin": _GSTIN,
                "address": "Ferry Road",
                "owner_name": "Settings Owner",
                "owner_mobile": "1234567890",
                "gst_filing": "Monthly",
            },
        )
        assert bad_wizard_mobile.status_code == 422
        assert "6, 7, 8 or 9" in bad_wizard_mobile.json()["detail"]
        bad_wizard_mail = owner.post(
            "/api/v1/settings/wizard",
            json={
                "trade_name": "North Shop",
                "gstin": _GSTIN,
                "address": "Ferry Road",
                "owner_name": "Settings Owner",
                "owner_mobile": _OWNER,
                "ca_email": "not-an-email",
                "gst_filing": "Monthly",
            },
        )
        assert bad_wizard_mail.status_code == 422
        assert bad_wizard_mail.json()["detail"] == "That email doesn’t look right."
        wizard = owner.post(
            "/api/v1/settings/wizard",
            json={
                "trade_name": "North Shop",
                "legal_name": "",
                "gstin": _GSTIN,
                "phone": "9847011111",
                "address": "Ferry Road",
                "owner_name": "Settings Owner",
                "owner_mobile": "90000 00401",
                "owner_email": "",
                "shop_name": "Main Shop",
                "godown_names": ["Godown A", "Godown B"],
                "gst_filing": "Monthly",
                "ca_name": "",
                "ca_email": "",
            },
        )
        assert wizard.status_code == 200, wizard.text
        assert wizard.json()["message"] == "Setup saved."
        assert wizard.json()["legal_name"] == "North Shop"
        names = {item["name"] for item in owner.get("/api/v1/locations").json()["items"] if item["is_active"]}
        assert names == {"Main Shop", "Godown A", "Godown B"}
        activity = owner.get("/api/v1/activity", params={"limit": 20})
        assert activity.status_code == 200
        details = [item["detail"] for item in activity.json()["items"]]
        assert "Completed shop setup" in details
        assert _PASSWORD not in activity.text
        assert "scrypt" not in activity.text
    finally:
        _reset()


def test_settings_feed_stock_suppliers_billing_and_dashboard() -> None:
    owner = _owner_client()
    try:
        saved = owner.put("/api/v1/settings/business", json=_business_body())
        assert saved.status_code == 200, saved.text
        gst = owner.put(
            "/api/v1/settings/gst",
            json={"gst_filing": "Quarterly", "ca_name": "Meera", "ca_email": "ca@firm.com"},
        )
        assert gst.status_code == 200, gst.text
        renamed = owner.put(
            "/api/v1/settings/business",
            json={**_business_body(), "trade_name": "Keane Tyres", "phone": "9847099999"},
        )
        assert renamed.status_code == 200, renamed.text
        loaded = owner.get("/api/v1/settings/business")
        assert loaded.json()["trade_name"] == "Keane Tyres"
        assert loaded.json()["gst_filing"] == "Quarterly"
        assert loaded.json()["ca_name"] == "Meera"
        dashboard = owner.get("/api/v1/dashboard")
        assert dashboard.status_code == 200, dashboard.text
        periods = [item["period"] for item in dashboard.json()["gst"]["items"]]
        assert any("–" in period for period in periods)
        billing = owner.get("/api/v1/billing")
        assert billing.status_code == 200, billing.text
        assert billing.json()["home_state"] == "32"
        assert billing.json()["discount_cap"] == "15.00"
        supplier = owner.post(
            "/api/v1/suppliers",
            json={"name": "Settings Depot", "gstin": _GSTIN, "credit_days": 21, "brands": ["MRF"]},
        )
        assert supplier.status_code == 201, supplier.text
        inward = owner.get("/api/v1/inward")
        assert inward.status_code == 200, inward.text
        assert any(row["name"] == "Settings Depot" and row["credit_days"] == 21 for row in inward.json()["suppliers"])
        orders = owner.get("/api/v1/orders")
        assert orders.status_code == 200, orders.text
        assert any(row["name"] == "Settings Depot" for row in orders.json()["suppliers"])
        product = owner.post(
            "/api/v1/products",
            json={
                "brand_code": "MRF",
                "size": "185/65 R15",
                "pattern": "Settings stock",
                "load_index": 88,
                "speed_rating": "H",
                "gst_code": "car",
                "invoice": 5000,
                "rsp": 7000,
                "selling": 6500,
            },
        )
        assert product.status_code == 201, product.text
        product_id = next(row["id"] for row in product.json()["products"] if row["pattern"] == "Settings stock")
        shop = next(row for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
        assert shop["lots_recorded"] is False
        posted = owner.post(
            f"/api/v1/locations/{shop['id']}/opening-stock",
            json={
                "idempotency_key": "settings-open-1",
                "lines": [{"product_id": product_id, "quantity": 4, "unit_cost": 4000, "dot": "12/26"}],
            },
        )
        assert posted.status_code == 200, posted.text
        listed = next(row for row in owner.get("/api/v1/locations").json()["items"] if row["id"] == shop["id"])
        assert listed["tyre_count"] == 4
        assert listed["stock_value"] == 16000
        assert listed["lots_recorded"] is True
        db = SessionLocal()
        try:
            lot = db.query(StockLot).filter(StockLot.location_id == shop["id"]).one()
            lot.quantity_unsold = 0
            db.commit()
        finally:
            db.close()
        sold = next(row for row in owner.get("/api/v1/locations").json()["items"] if row["id"] == shop["id"])
        assert sold["tyre_count"] == 0
        assert sold["lots_recorded"] is True
        again = owner.get("/api/v1/settings/business")
        assert again.json()["gst_filing"] == "Quarterly"
        limits = owner.get("/api/v1/settings/discount-limits")
        assert limits.status_code == 200
        assert limits.json()["counter_percent"] == "5.00"
    finally:
        _reset()


def test_sold_out_location_with_stock_history_stays() -> None:
    owner = _owner_client()
    try:
        created = owner.post("/api/v1/locations", json={"name": "History godown", "location_type": "godown"})
        assert created.status_code == 201, created.text
        location_id = created.json()["id"]
        product = owner.post(
            "/api/v1/products",
            json={
                "brand_code": "APL",
                "size": "195/65 R15",
                "pattern": "History stock",
                "load_index": 91,
                "speed_rating": "V",
                "gst_code": "car",
                "invoice": 4800,
                "rsp": 6800,
                "selling": 6400,
            },
        )
        assert product.status_code == 201, product.text
        product_id = next(row["id"] for row in product.json()["products"] if row["pattern"] == "History stock")
        posted = owner.post(
            f"/api/v1/locations/{location_id}/opening-stock",
            json={
                "idempotency_key": "settings-history-1",
                "lines": [{"product_id": product_id, "quantity": 2, "unit_cost": 3900, "dot": ""}],
            },
        )
        assert posted.status_code == 200, posted.text
        db = SessionLocal()
        try:
            db.query(StockLot).filter(StockLot.location_id == location_id).update({StockLot.quantity_unsold: 0})
            db.commit()
        finally:
            db.close()
        blocked = owner.delete(f"/api/v1/locations/{location_id}")
        assert blocked.status_code == 409
        assert "stock records" in blocked.json()["detail"]
        wizard = owner.post(
            "/api/v1/settings/wizard",
            json={
                "trade_name": "Keane Workshop",
                "legal_name": "Keane Workshop LLP",
                "gstin": _GSTIN,
                "phone": "9847012345",
                "address": "12 Market Road, Kochi",
                "owner_name": "Settings Owner",
                "owner_mobile": _OWNER,
                "shop_name": "Shop",
                "godown_names": [],
                "gst_filing": "Monthly",
            },
        )
        assert wizard.status_code == 200, wizard.text
        assert "History godown" in wizard.json()["message"]
        names = {item["name"] for item in owner.get("/api/v1/locations").json()["items"]}
        assert "History godown" in names
    finally:
        _reset()


def _billing_rules(**overrides: object) -> dict:
    body = {
        "bill_prefix": "INV/26-27/",
        "next_bill_number": 1,
        "bill_footer": "Goods once sold will not be taken back",
        "owner_percent": "15.00",
        "manager_percent": "10.00",
        "counter_percent": "5.00",
    }
    body.update(overrides)
    return body


def test_billing_rules_persist_and_reject_bad_values() -> None:
    owner = _owner_client()
    try:
        loaded = owner.get("/api/v1/settings/billing-rules")
        assert loaded.status_code == 200, loaded.text
        assert loaded.json()["bill_prefix"].startswith("INV/")
        assert loaded.json()["next_bill_number"] >= 1
        saved = owner.put("/api/v1/settings/billing-rules", json=_billing_rules(next_bill_number=12))
        assert saved.status_code == 200, saved.text
        assert saved.json()["bill_prefix"] == "INV/26-27/"
        assert saved.json()["next_bill_number"] == 12
        assert saved.json()["next_bill_label"] == "INV/26-27/0012"
        assert saved.json()["bill_footer"] == "Goods once sold will not be taken back"
        assert saved.json()["counter_percent"] == "5.00"
        again = TestClient(app)
        assert again.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD}).status_code == 200
        refreshed = again.get("/api/v1/settings/billing-rules")
        assert refreshed.json()["next_bill_number"] == 12
        assert refreshed.json()["bill_footer"] == "Goods once sold will not be taken back"
        business = owner.put("/api/v1/settings/business", json=_business_body())
        assert business.status_code == 200, business.text
        kept = owner.get("/api/v1/settings/billing-rules")
        assert kept.json()["bill_prefix"] == "INV/26-27/"
        assert kept.json()["next_bill_number"] == 12
        blank = owner.put("/api/v1/settings/billing-rules", json=_billing_rules(bill_prefix="  "))
        assert blank.status_code == 422
        zero = owner.put("/api/v1/settings/billing-rules", json=_billing_rules(next_bill_number=0))
        assert zero.status_code == 422
        high = owner.put("/api/v1/settings/billing-rules", json=_billing_rules(owner_percent="51", manager_percent="10", counter_percent="5"))
        assert high.status_code == 422
        above = owner.put("/api/v1/settings/billing-rules", json=_billing_rules(owner_percent="10", manager_percent="11", counter_percent="5"))
        assert above.status_code == 422
    finally:
        _reset()


def test_billing_rules_are_owner_only() -> None:
    owner = _owner_client()
    try:
        digest = hash_password(_PASSWORD)
        db = SessionLocal()
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            for mobile, role, name in ((_MANAGER, "manager", "Mina"), (_COUNTER, "counter", "Ravi"), (_ACCOUNTS, "accounts", "Diya")):
                db.add(
                    User(
                        dealer_setup_id=dealer_id,
                        name=name,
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
        for mobile in (_MANAGER, _COUNTER, _ACCOUNTS):
            client = TestClient(app)
            assert client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD}).status_code == 200
            assert client.get("/api/v1/settings/billing-rules").status_code == 403
            assert client.put("/api/v1/settings/billing-rules", json=_billing_rules()).status_code == 403
            assert client.put(
                "/api/v1/settings/discount-limits",
                json={"owner_percent": "12", "manager_percent": "8", "counter_percent": "4"},
            ).status_code == 403
    finally:
        _reset()
