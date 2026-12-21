"""Billing reads catalogue prices and stock, then writes bills, payments, and lost sales."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.auth.permissions import DEFAULT_DISCOUNTS
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.crm import Enquiry
from app.models.inventory import StockLot, StockMovement
from app.models.products import Product
from app.models.settings import BusinessProfile, Supplier
from tests.invoice_cleanup import drop_invoice_documents
from app.models.setup import DealerSetup
from app.utils.dates import workshop_today

_OWNER = "9000000701"
_MANAGER = "9000000702"
_COUNTER = "9000000703"
_ACCOUNTS = "9000000704"
_PASSWORD = "billing-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)
_STOCK_TABLES = (
    "stock_movements",
    "stock_lots",
    "supplier_payments",
    "supplier_credit_notes",
    "purchase_lines",
    "purchase_invoices",
    "cash_expenses",
    "purchase_order_events",
    "purchase_order_payments",
    "purchase_order_lines",
    "purchase_orders",
    "opening_stock_submissions",
    "order_sequences",
)


def _reset() -> None:
    db = SessionLocal()
    try:
        present = {
            row[0]
            for row in db.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        }
        for table in (
            "sales_order_emails",
            "sales_order_events",
            "sales_order_payments",
            "sales_order_lines",
            "sales_orders",
            "complaint_events",
            "complaints",
            "lost_sales",
            "customer_payments",
            "sales_bill_services",
            "sales_bill_lines",
            "sales_bills",
            "vehicles",
            "customers",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        drop_invoice_documents(db, present)
        for table in _STOCK_TABLES:
            db.execute(text(f"DELETE FROM {table}"))
        db.query(Product).delete(synchronize_session=False)
        db.query(Supplier).filter(Supplier.name.ilike("Billing %")).delete(synchronize_session=False)
        db.query(Enquiry).filter(Enquiry.mobile == "9876500701").delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        if ids:
            db.query(ActivityLog).filter(
                (ActivityLog.actor_user_id.in_(ids)) | (ActivityLog.subject_user_id.in_(ids))
            ).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserLocation).filter(UserLocation.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        today = workshop_today()
        start = today.year if today.month >= 4 else today.year - 1
        profile = db.query(BusinessProfile).one_or_none()
        if profile is not None:
            profile.bill_prefix = f"INV/{str(start)[2:]}-{str(start + 1)[2:]}/"
            profile.next_bill_number = 1
            profile.bill_footer = ""
        limits = db.query(DiscountLimits).one_or_none()
        if limits is not None:
            limits.owner_percent = DEFAULT_DISCOUNTS["owner_percent"]
            limits.manager_percent = DEFAULT_DISCOUNTS["manager_percent"]
            limits.counter_percent = DEFAULT_DISCOUNTS["counter_percent"]
            limits.accounts_percent = DEFAULT_DISCOUNTS["accounts_percent"]
        db.commit()
    finally:
        db.close()


def _client(role: str, mobile: str) -> TestClient:
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        user = User(
            dealer_setup_id=dealer_id,
            name=f"Billing {role}",
            mobile=mobile,
            role=role,
            password_hash=digest,
            is_active=True,
            all_locations=True,
            must_change_password=False,
        )
        db.add(user)
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    signed_in = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return client


def _stocked(owner: TestClient, quantity: int = 4, **product: object) -> int:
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
    body.update(product)
    created = owner.post("/api/v1/products", json=body)
    assert created.status_code == 201, created.text
    product_id = int(
        next(
            row["id"]
            for row in created.json()["products"]
            if row["pattern"] == body["pattern"] and row["brand_code"] == body["brand_code"]
        )
    )
    supplier = owner.post(
        "/api/v1/suppliers",
        json={"name": "Billing Depot", "gstin": "32ABCDE1234F1Z5", "credit_days": 30, "brands": [body["brand_code"]]},
    )
    assert supplier.status_code == 201, supplier.text
    shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
    posted = owner.post(
        "/api/v1/inward/invoices",
        json={
            "supplier_id": supplier.json()["id"],
            "invoice_number": f"BILL-{product_id}",
            "invoice_date": "2026-12-01",
            "paid_now": False,
            "lines": [
                {
                    "product_id": product_id,
                    "description": "MRF ZLX",
                    "quantity": quantity,
                    "rate": 5000,
                    "trade_percent": 0,
                    "dot": "",
                    "location_id": shop,
                }
            ],
        },
    )
    assert posted.status_code == 201, posted.text
    return product_id


def _bill(product_id: int, **overrides: object) -> dict:
    body = {
        "idempotency_key": "bill-key-1",
        "phone": "9876500701",
        "name": "Anil Kumar",
        "segment": "Private",
        "vehicle_no": "KL 07 AB 1234",
        "model": "Swift",
        "odometer": 42000,
        "payment_mode": "UPI",
        "paid_amount": 15340,
        "lines": [{"product_id": product_id, "quantity": 2, "price": 6500}],
        "services": [],
        "discount_percent": 0,
    }
    body.update(overrides)
    return body


def test_billing_board_uses_catalogue_prices_and_hides_cost_from_counter() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        product_id = _stocked(owner)
        board = counter.get("/api/v1/billing")
        assert board.status_code == 200, board.text
        body = board.json()
        row = next(item for item in body["products"] if item["id"] == product_id)
        assert row["selling"] == 6500
        assert row["rsp"] == 7000
        assert row["stock"] == 4
        assert "cost" not in row
        assert "landing_cost" not in row
        assert body["discount_cap"] == "5.00"
        assert body["see_cost"] is False
        assert accounts.get("/api/v1/billing").status_code == 403
        assert accounts.post("/api/v1/billing/bills", json=_bill(product_id)).status_code == 403
        assert accounts.post(
            "/api/v1/billing/lost-sales",
            json={"phone": "9876500701", "name": "Anil", "size": "185/65 R15", "quantity": 1, "reason": "Just enquiring"},
        ).status_code == 403
        assert owner.get("/api/v1/billing").json()["see_cost"] is True
    finally:
        owner.close()
        counter.close()
        accounts.close()
        _reset()


def test_bill_posts_tax_stock_payment_and_customer() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner)
        created = owner.post("/api/v1/billing/bills", json=_bill(product_id))
        assert created.status_code == 201, created.text
        invoice = created.json()
        assert invoice["number"].startswith("INV/")
        assert invoice["taxable"] == 13000
        assert invoice["gst"] == 2340
        assert invoice["total"] == 15340
        assert invoice["interstate"] is False
        assert invoice["tax"][0]["cgst"] == 1170
        assert invoice["tax"][0]["sgst"] == 1170
        assert invoice["payment_mode"] == "UPI"
        assert invoice["paid_amount"] == 15340
        assert invoice["tally"] == "Pending"
        assert invoice["email_sent"] is False
        history = owner.get("/api/v1/billing/bills")
        assert history.status_code == 200
        row = history.json()["items"][0]
        assert row["number"] == invoice["number"]
        assert row["customer"] == "Anil Kumar"
        assert row["vehicle"] == "KL 07 AB 1234"
        assert row["tyres"] == 2
        assert row["amount"] == 15340
        found = owner.get("/api/v1/billing/customers/9876500701")
        assert found.status_code == 200
        assert found.json()["name"] == "Anil Kumar"
        assert found.json()["vehicles"][0]["vehicle_no"] == "KL 07 AB 1234"
        again = owner.post("/api/v1/billing/bills", json=_bill(product_id))
        assert again.status_code == 200
        assert again.json()["id"] == invoice["id"]
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 1
            lot = db.query(StockLot).one()
            assert lot.quantity_unsold == 2
            sale = db.query(StockMovement).filter(StockMovement.kind == "sale").one()
            assert sale.quantity == 2
            assert db.query(StockMovement).filter(StockMovement.kind == "sale").count() == 1
            from app.models.billing import CustomerPayment
            from app.services.inventory import unsold_at_location, unsold_by_product

            payment = db.query(CustomerPayment).one()
            assert float(payment.amount) == 15340
            assert payment.mode == "UPI"
            workshop_id = lot.dealer_setup_id
            assert unsold_by_product(db, workshop_id)[product_id] == 2
            assert unsold_at_location(db, lot.location_id) == 2
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()
        catalogue = owner.get("/api/v1/products/catalogue").json()
        product = next(item for item in catalogue["products"] if item["id"] == product_id)
        assert product["stock"] == 2
        assert product["sold_90"] == 2
        dashboard = owner.get("/api/v1/dashboard")
        assert dashboard.status_code == 200, dashboard.text
        sales = next(card for card in dashboard.json()["kpis"] if card["label"] == "Sales this month")
        assert sales["available"] is True
        assert sales["detail"] == "2 tyres"
    finally:
        owner.close()
        _reset()


def test_interstate_gstin_charges_igst() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        saved = owner.put(
            "/api/v1/settings/business",
            json={
                "trade_name": "Billing Shop",
                "legal_name": "Billing Shop",
                "gstin": "32ABCDE1234F1Z5",
                "phone": "0484000000",
                "email": "shop@example.com",
                "address": "Main road",
            },
        )
        assert saved.status_code == 200, saved.text
        product_id = _stocked(owner)
        created = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, customer_gstin="29ABCDE1234F1Z5", idempotency_key="bill-igst"),
        )
        assert created.status_code == 201, created.text
        invoice = created.json()
        assert invoice["interstate"] is True
        assert invoice["tax"][0]["igst"] == 2340
        assert invoice["tax"][0]["cgst"] == 0
    finally:
        owner.close()
        _reset()


def test_stock_discount_payment_and_empty_bill_are_rejected() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
        product_id = _stocked(owner, quantity=2)
        short = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="short", lines=[{"product_id": product_id, "quantity": 3, "price": 6500}], paid_amount=23010),
        )
        assert short.status_code == 422
        assert "stock" in short.text.lower()
        empty = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="empty", lines=[], paid_amount=0))
        assert empty.status_code == 422
        assert "tyre or" in empty.text.lower()
        over = counter.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="disc", discount_percent=6, discount_reason="Regular customer", paid_amount=14419.6),
        )
        assert over.status_code == 403
        cut = counter.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="cut",
                lines=[{"product_id": product_id, "quantity": 2, "price": 6000}],
                paid_amount=14160,
            ),
        )
        assert cut.status_code == 403
        mismatch = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="pay", paid_amount=100))
        assert mismatch.status_code == 422
        bad_phone = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="phone", phone="123"))
        assert bad_phone.status_code == 422
    finally:
        owner.close()
        counter.close()
        _reset()


def test_four_tyres_make_alignment_free_and_service_bill_needs_no_stock() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=4)
        created = owner.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="free-svc",
                lines=[{"product_id": product_id, "quantity": 4, "price": 6500}],
                services=[{"name": "Alignment"}],
                paid_amount=30680,
            ),
        )
        assert created.status_code == 201, created.text
        invoice = created.json()
        alignment = next(row for row in invoice["services"] if row["name"] == "Alignment")
        assert alignment["free"] is True
        assert alignment["amount"] == 0
        assert invoice["free_service_value"] == 550
        assert invoice["total"] == 30680
        service = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "svc-only",
                "phone": "9876500701",
                "name": "Anil Kumar",
                "segment": "Private",
                "vehicle_no": "KL 07 AB 1234",
                "model": "Swift",
                "payment_mode": "Cash",
                "paid_amount": 649,
                "lines": [],
                "services": [{"name": "Alignment", "charge": True}],
            },
        )
        assert service.status_code == 201, service.text
        assert service.json()["service_only"] is True
        assert service.json()["total"] == 649
        history = owner.get("/api/v1/billing/bills").json()["items"]
        assert history[0]["service_only"] is True
        assert history[0]["tyres"] is None
    finally:
        owner.close()
        _reset()


def test_lost_sale_opens_a_walk_in_enquiry() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        saved = owner.post(
            "/api/v1/billing/lost-sales",
            json={
                "phone": "9876500701",
                "name": "Anil Kumar",
                "size": "185/65 R15",
                "quantity": 4,
                "reason": "Price too high",
                "vehicle_no": "KL 07 AB 1234",
            },
        )
        assert saved.status_code == 201, saved.text
        assert saved.json()["reason"] == "Price too high"
        db = SessionLocal()
        try:
            from app.models.billing import LostSale

            lost = db.query(LostSale).one()
            assert lost.enquiry_id == saved.json()["enquiry_id"]
            assert lost.reason == "Price too high"
        finally:
            db.close()
        enquiry = owner.get("/api/v1/enquiries", params={"called": "all", "source": "walk_in_no_purchase"})
        assert enquiry.status_code == 200, enquiry.text
        item = next(row for row in enquiry.json()["items"] if row["mobile"] == "9876500701")
        assert item["source"] == "walk_in_no_purchase"
        assert "185/65 R15" in (item["requirement"] or "")
        assert "Price too high" in (item["requirement"] or "")
        missing = owner.post(
            "/api/v1/billing/lost-sales",
            json={"phone": "", "name": "Anil", "size": "185/65 R15", "quantity": 2, "reason": "Just enquiring"},
        )
        assert missing.status_code == 201, missing.text
        blank = owner.get("/api/v1/enquiries", params={"called": "all", "source": "walk_in_no_purchase"})
        assert any(row["customer_name"] == "Anil" and row["mobile"] is None for row in blank.json()["items"])
    finally:
        owner.close()
        _reset()


def test_bills_accept_each_payment_method_once() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        product_id = _stocked(owner)
        shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
        supplier_id = owner.get("/api/v1/inward").json()["suppliers"][0]["id"]
        topped = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier_id,
                "invoice_number": "BILL-PAY-2",
                "invoice_date": "2026-12-02",
                "lines": [
                    {
                        "product_id": product_id,
                        "quantity": 4,
                        "rate": 5000,
                        "trade_percent": 0,
                        "dot": "",
                        "location_id": shop,
                    }
                ],
            },
        )
        assert topped.status_code == 201, topped.text
        methods = ["Cash", "UPI", "Card", "Bank transfer", "Cheque"]
        for index, mode in enumerate(methods):
            body = _bill(
                product_id,
                idempotency_key=f"bill-mode-{index}",
                payment_mode="Bank Transfer" if mode == "Bank transfer" else mode,
                paid_amount=7670,
                lines=[{"product_id": product_id, "quantity": 1, "price": 6500}],
            )
            created = counter.post("/api/v1/billing/bills", json=body)
            assert created.status_code == 201, created.text
            invoice = created.json()
            assert invoice["payment_mode"] == mode
            assert invoice["paid_amount"] == 7670
            again = counter.post("/api/v1/billing/bills", json=body)
            assert again.status_code == 200
            assert again.json()["id"] == invoice["id"]
            assert again.json()["payment_mode"] == mode
        rejected = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="bill-mode-bad", payment_mode="Wallet", paid_amount=7670, lines=[{"product_id": product_id, "quantity": 1, "price": 6500}]),
        )
        assert rejected.status_code == 422
        assert accounts.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="bill-mode-accounts")).status_code == 403
        history = owner.get("/api/v1/billing/bills").json()["items"]
        assert sorted(row["payment"] for row in history) == sorted(methods)
        db = SessionLocal()
        try:
            from app.models.billing import CustomerPayment

            payments = db.query(CustomerPayment).order_by(CustomerPayment.id).all()
            assert [row.mode for row in payments] == methods
            assert all(float(row.amount) == 7670 for row in payments)
            assert len(payments) == 5
        finally:
            db.close()
    finally:
        owner.close()
        counter.close()
        accounts.close()
        _reset()


def _rules(owner: TestClient, **overrides: object) -> dict:
    body = {
        "bill_prefix": "KT/",
        "next_bill_number": 7,
        "bill_footer": "Keep this bill for warranty claims.",
        "owner_percent": "15.00",
        "manager_percent": "10.00",
        "counter_percent": "5.00",
    }
    body.update(overrides)
    saved = owner.put("/api/v1/settings/billing-rules", json=body)
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_configured_prefix_sequence_footer_and_history() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
        product_id = _stocked(owner, quantity=8)
        _rules(owner)
        first = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="rules-1"))
        assert first.status_code == 201, first.text
        assert first.json()["number"] == "KT/0007"
        assert first.json()["footer_note"] == "Keep this bill for warranty claims."
        second = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="rules-2", phone="9876500702"),
        )
        assert second.status_code == 201, second.text
        assert second.json()["number"] == "KT/0008"
        replay = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="rules-1"))
        assert replay.status_code == 200
        assert replay.json()["number"] == "KT/0007"
        changed = owner.put(
            "/api/v1/settings/billing-rules",
            json={
                "bill_prefix": "NEW/",
                "next_bill_number": 20,
                "bill_footer": "New footer",
                "owner_percent": "12.00",
                "manager_percent": "8.00",
                "counter_percent": "3.00",
            },
        )
        assert changed.status_code == 200, changed.text
        historical = owner.get(f"/api/v1/billing/bills/{first.json()['id']}")
        assert historical.status_code == 200, historical.text
        assert historical.json()["number"] == "KT/0007"
        assert historical.json()["footer_note"] == "Keep this bill for warranty claims."
        assert historical.json()["discount_percent"] == 0
        later = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="rules-3", phone="9876500703"),
        )
        assert later.status_code == 201, later.text
        assert later.json()["number"] == "NEW/0020"
        assert later.json()["footer_note"] == "New footer"
        used = owner.put(
            "/api/v1/settings/billing-rules",
            json={
                "bill_prefix": "KT/",
                "next_bill_number": 7,
                "bill_footer": "",
                "owner_percent": "12.00",
                "manager_percent": "8.00",
                "counter_percent": "3.00",
            },
        )
        assert used.status_code == 422
        board = counter.get("/api/v1/billing")
        assert board.json()["discount_cap"] == "3.00"
        refused = counter.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="rules-cap",
                phone="9876500704",
                discount_percent=4,
                discount_reason="Regular customer",
                paid_amount=14726.4,
                lines=[{"product_id": product_id, "quantity": 2, "price": 6240}],
            ),
        )
        assert refused.status_code == 403
        still = owner.get(f"/api/v1/billing/bills/{first.json()['id']}")
        assert still.json()["discount_percent"] == 0
        assert still.json()["number"] == "KT/0007"
    finally:
        owner.close()
        counter.close()
        _reset()


def test_concurrent_bills_receive_unique_numbers() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    other = TestClient(app)
    assert other.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD}).status_code == 200
    try:
        product_id = _stocked(owner, quantity=6)
        _rules(owner, bill_prefix="CON/", next_bill_number=1, bill_footer="")

        def place(client: TestClient, key: str, phone: str) -> str:
            response = client.post(
                "/api/v1/billing/bills",
                json=_bill(product_id, idempotency_key=key, phone=phone, lines=[{"product_id": product_id, "quantity": 1, "price": 6500}], paid_amount=7670),
            )
            assert response.status_code == 201, response.text
            return response.json()["number"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(place, owner, "bill-concurrent-1", "9876500711")
            second = pool.submit(place, other, "bill-concurrent-2", "9876500712")
            numbers = [first.result(), second.result()]
        assert sorted(numbers) == ["CON/0001", "CON/0002"]
    finally:
        owner.close()
        other.close()
        _reset()


def _customer_name(mobile: str) -> str:
    db = SessionLocal()
    try:
        from app.models.billing import Customer

        return db.query(Customer).filter(Customer.mobile == mobile).one().name
    finally:
        db.close()


def _bill_count() -> int:
    db = SessionLocal()
    try:
        from app.models.billing import SalesBill

        return db.query(SalesBill).count()
    finally:
        db.close()


def test_existing_customer_blank_name_is_rejected_without_changes() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=4)
        created = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="named"))
        assert created.status_code == 201, created.text
        before_bills = _bill_count()
        rejected = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="blank-existing", name="", paid_amount=15340),
        )
        assert rejected.status_code == 422, rejected.text
        assert "name" in rejected.text.lower()
        assert _customer_name("9876500701") == "Anil Kumar"
        assert _bill_count() == before_bills
        found = owner.get("/api/v1/billing/customers/9876500701")
        assert found.status_code == 200, found.text
        blank_id = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="blank-id", customer_id=found.json()["id"], name="   "),
        )
        assert blank_id.status_code == 422, blank_id.text
        assert _customer_name("9876500701") == "Anil Kumar"
        assert _bill_count() == before_bills
    finally:
        owner.close()
        _reset()


def test_walk_in_bill_keeps_blank_name_as_walk_in_customer() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=2)
        created = owner.post(
            "/api/v1/billing/bills",
            json=_bill(product_id, idempotency_key="walk-in", phone="9876500799", name="", paid_amount=15340),
        )
        assert created.status_code == 201, created.text
        assert created.json()["customer"] == "Walk-in customer"
        assert _customer_name("9876500799") == "Walk-in customer"
    finally:
        owner.close()
        _reset()


def _alignment_total() -> float:
    return 649.0


def test_service_bill_totals_follow_purchase_history_and_payment_must_match() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=8)
        fresh = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "svc-new",
                "phone": "9876500781",
                "name": "Kiran Das",
                "segment": "Private",
                "payment_mode": "UPI",
                "paid_amount": _alignment_total(),
                "lines": [],
                "services": [{"name": "Alignment"}],
            },
        )
        assert fresh.status_code == 201, fresh.text
        assert fresh.json()["total"] == _alignment_total()
        assert fresh.json()["services"][0]["free"] is False

        mismatch = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "svc-mismatch",
                "phone": "9876500782",
                "name": "Kiran Das",
                "segment": "Private",
                "payment_mode": "Cash",
                "paid_amount": 100,
                "lines": [],
                "services": [{"name": "Alignment"}],
            },
        )
        assert mismatch.status_code == 422, mismatch.text
        assert "Payment amount must match the bill total." in mismatch.text

        purchased = owner.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="four-tyres",
                phone="9876500783",
                name="Meera Shah",
                lines=[{"product_id": product_id, "quantity": 4, "price": 6500}],
                services=[{"name": "Alignment"}],
                paid_amount=30680,
            ),
        )
        assert purchased.status_code == 201, purchased.text
        assert purchased.json()["services"][0]["free"] is True
        assert purchased.json()["total"] == 30680

        charged_follow_up = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "follow-wrong-pay",
                "phone": "9876500783",
                "name": "Meera Shah",
                "segment": "Private",
                "payment_mode": "Card",
                "paid_amount": _alignment_total(),
                "lines": [],
                "services": [{"name": "Alignment"}],
            },
        )
        assert charged_follow_up.status_code == 422, charged_follow_up.text
        assert "Payment amount must match the bill total." in charged_follow_up.text

        follow_up = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "follow-free",
                "phone": "9876500783",
                "name": "Meera Shah",
                "segment": "Private",
                "payment_mode": "Card",
                "paid_amount": 0,
                "lines": [],
                "services": [{"name": "Alignment"}],
            },
        )
        assert follow_up.status_code == 201, follow_up.text
        invoice = follow_up.json()
        assert invoice["service_only"] is True
        assert invoice["total"] == 0
        assert invoice["services"][0]["free"] is True
        assert invoice["services"][0]["amount"] == 0

        db = SessionLocal()
        try:
            from datetime import timedelta

            from app.models.billing import SalesBill

            source = db.query(SalesBill).filter(SalesBill.idempotency_key == "four-tyres").one()
            used = db.query(SalesBill).filter(SalesBill.idempotency_key == "follow-free").one()
            source.bill_date = source.bill_date - timedelta(days=1)
            db.commit()
            assert used.bill_date > source.bill_date
        finally:
            db.close()

        again = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "follow-used",
                "phone": "9876500783",
                "name": "Meera Shah",
                "segment": "Private",
                "payment_mode": "UPI",
                "paid_amount": _alignment_total(),
                "lines": [],
                "services": [{"name": "Alignment"}],
            },
        )
        assert again.status_code == 201, again.text
        assert again.json()["total"] == _alignment_total()
        assert again.json()["services"][0]["free"] is False

        mixed = owner.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="mixed-free",
                phone="9876500784",
                name="Mixed Buyer",
                lines=[{"product_id": product_id, "quantity": 4, "price": 6500}],
                services=[{"name": "Alignment"}],
                paid_amount=30680,
            ),
        )
        assert mixed.status_code == 201, mixed.text
        assert mixed.json()["services"][0]["free"] is True
        assert mixed.json()["total"] == 30680
        db = SessionLocal()
        try:
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()
    finally:
        owner.close()
        _reset()
