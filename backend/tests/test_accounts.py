"""GST summary for Accounts. Reads posted bills and purchases. Does not file returns."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, Location, User, UserLocation, UserSession
from app.models.billing import Customer, SalesBill, SalesBillLine, SalesBillService
from app.models.inventory import PurchaseInvoice, PurchaseLine, SupplierCreditNote, SupplierPayment
from app.models.products import CatalogueBrand, GstCategory, Product, TyreSize
from app.models.settings import BusinessProfile, Supplier
from app.models.setup import DealerSetup
from app.services.inventory import money
from app.services.products_admin import ensure_catalogue
from app.utils.dates import workshop_today

_OWNER = "9000000801"
_MANAGER = "9000000802"
_COUNTER = "9000000803"
_ACCOUNTS = "9000000804"
_PASSWORD = "accounts-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)
_GSTIN = "32ABCDE1234F1Z5"
_OTHER_GSTIN = "29ABCDE1234F1Z5"


def _ensure_workshop() -> None:
    """Later schema tests can leave the pytest workshop with no owner or GST categories."""
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        owner = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).first()
        if owner is None:
            db.add(
                User(
                    dealer_setup_id=dealer_id,
                    name="Accounts keeper",
                    mobile="9000000800",
                    role="owner",
                    password_hash=hash_password(_PASSWORD),
                    is_active=True,
                    all_locations=True,
                    must_change_password=False,
                )
            )
        # A single inserted category would stop the catalogue seed and hide Service GST.
        ensure_catalogue(db, dealer_id)
        db.commit()
    finally:
        db.close()


def _reset() -> None:
    _ensure_workshop()
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        for table in (
            "customer_payments",
            "sales_bill_services",
            "sales_bill_lines",
            "sales_bills",
            "vehicles",
            "customers",
            "supplier_payments",
            "supplier_credit_notes",
            "purchase_lines",
            "purchase_invoices",
        ):
            db.execute(text(f"DELETE FROM {table}"))
        db.query(Product).filter(Product.pattern == "GSTSUM").delete(synchronize_session=False)
        db.query(Supplier).filter(Supplier.name.ilike("GST %")).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        if ids:
            db.query(ActivityLog).filter(
                (ActivityLog.actor_user_id.in_(ids)) | (ActivityLog.subject_user_id.in_(ids))
            ).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserLocation).filter(UserLocation.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        profile = db.query(BusinessProfile).one_or_none()
        if profile is not None:
            profile.gstin = _GSTIN
            profile.trade_name = "GST Workshop"
            profile.gst_filing = "Monthly"
            profile.ca_name = ""
            profile.ca_email = ""
        category = db.query(GstCategory).filter(GstCategory.code == "car").one_or_none()
        if category is not None:
            category.rate = Decimal("18.00")
            category.hsn = "40111010"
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
                name=f"Accounts {role}",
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


def _ids() -> tuple[int, int, int, int]:
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        owner = db.query(User).filter(User.mobile == _OWNER).one()
        brand = db.query(CatalogueBrand).filter(CatalogueBrand.code == "MRF").one_or_none()
        if brand is None:
            brand = CatalogueBrand(dealer_setup_id=dealer_id, code="MRF", name="MRF", color="#579bfc")
            db.add(brand)
            db.flush()
        size = db.query(TyreSize).filter(TyreSize.label == "185/65 R15").one_or_none()
        if size is None:
            size = TyreSize(dealer_setup_id=dealer_id, label="185/65 R15", required_load=88, required_speed="H")
            db.add(size)
            db.flush()
        product = db.query(Product).filter(Product.pattern == "GSTSUM").one_or_none()
        if product is None:
            product = Product(
                dealer_setup_id=dealer_id,
                brand_id=brand.id,
                size_id=size.id,
                pattern="GSTSUM",
                pattern_key="gstsum",
                load_index=88,
                speed_rating="H",
                gst_code="car",
                hsn="40111010",
            )
            db.add(product)
            db.flush()
        shop = db.query(Location).filter(Location.code == "SHOP").one()
        db.commit()
        return dealer_id, owner.id, product.id, shop.id
    finally:
        db.close()


def _customer(dealer_id: int, name: str, phone: str, gstin: str = "") -> int:
    db = SessionLocal()
    try:
        row = Customer(dealer_setup_id=dealer_id, name=name, mobile=phone, segment="Fleet" if gstin else "Private", gstin=gstin)
        db.add(row)
        db.commit()
        return row.id
    finally:
        db.close()


def _bill(
    *,
    dealer_id: int,
    owner_id: int,
    product_id: int,
    customer_id: int,
    number: str,
    on: date,
    name: str,
    gstin: str,
    taxable: Decimal,
    gst: Decimal,
    interstate: bool = False,
    discount: Decimal = Decimal("0"),
    offer: Decimal = Decimal("0"),
    line_amount: Decimal | None = None,
    rate: Decimal = Decimal("18"),
    hsn: str = "40111010",
    quantity: int = 2,
    service_only: bool = False,
    service_amount: Decimal = Decimal("0"),
) -> None:
    amount = line_amount if line_amount is not None else taxable
    db = SessionLocal()
    try:
        bill = SalesBill(
            dealer_setup_id=dealer_id,
            customer_id=customer_id,
            number=number,
            idempotency_key=number,
            bill_date=on,
            customer_name=name,
            phone="9876500801",
            segment="Fleet" if gstin else "Private",
            customer_gstin=gstin,
            payment_mode="UPI",
            discount_percent=discount,
            discount_amount=money(amount * discount / Decimal("100")) if not service_only else money(service_amount * discount / Decimal("100")),
            offer_amount=offer,
            tyre_amount=Decimal("0") if service_only else amount,
            service_amount=service_amount,
            taxable_amount=taxable,
            gst_amount=gst,
            total_amount=money(taxable + gst),
            paid_amount=money(taxable + gst),
            interstate=interstate,
            service_only=service_only,
            tyre_count=0 if service_only else quantity,
            posted_by=owner_id,
        )
        db.add(bill)
        db.flush()
        if not service_only:
            db.add(
                SalesBillLine(
                    bill_id=bill.id,
                    product_id=product_id,
                    brand_code="MRF",
                    brand_name="MRF",
                    size="185/65 R15",
                    pattern="GSTSUM",
                    quantity=quantity,
                    list_price=amount / quantity,
                    price=amount / quantity,
                    amount=amount,
                    gst_rate=rate,
                    hsn=hsn,
                )
            )
        if service_amount:
            db.add(
                SalesBillService(
                    bill_id=bill.id,
                    name="Wheel alignment",
                    quantity=1,
                    rate=service_amount,
                    amount=service_amount,
                    free=False,
                    gst_rate=Decimal("18"),
                    hsn="998714",
                )
            )
        db.commit()
    finally:
        db.close()


def _purchase(
    *,
    dealer_id: int,
    owner_id: int,
    product_id: int,
    location_id: int,
    supplier_name: str,
    gstin: str,
    number: str,
    on: date,
    taxable: Decimal,
    gst: Decimal,
    interstate: bool = False,
) -> tuple[int, int]:
    db = SessionLocal()
    try:
        supplier = Supplier(dealer_setup_id=dealer_id, name=supplier_name, gstin=gstin, brands=["MRF"])
        db.add(supplier)
        db.flush()
        half = money(gst / 2)
        invoice = PurchaseInvoice(
            dealer_setup_id=dealer_id,
            supplier_id=supplier.id,
            invoice_number=number,
            invoice_date=on,
            due_date=on,
            brand_code="MRF",
            location_id=location_id,
            taxable_amount=taxable,
            gst_amount=gst,
            total_amount=money(taxable + gst),
            interstate=interstate,
            posted_by=owner_id,
            supplier_gstin=gstin,
            cgst_amount=Decimal("0") if interstate else half,
            sgst_amount=Decimal("0") if interstate else money(gst - half),
            igst_amount=gst if interstate else Decimal("0"),
        )
        db.add(invoice)
        db.flush()
        db.add(
            PurchaseLine(
                invoice_id=invoice.id,
                product_id=product_id,
                location_id=location_id,
                quantity=2,
                rate=taxable / 2,
                gst_rate=Decimal("18"),
                taxable_amount=taxable,
                unit_cost=taxable / 2,
                hsn="40111010",
                cgst_amount=invoice.cgst_amount,
                sgst_amount=invoice.sgst_amount,
                igst_amount=invoice.igst_amount,
            )
        )
        db.commit()
        return supplier.id, invoice.id
    finally:
        db.close()


def _credit(
    *,
    dealer_id: int,
    owner_id: int,
    supplier_id: int,
    on: date,
    amount: Decimal,
    taxable: Decimal,
    gst: Decimal,
    reason: str,
    reference: str,
    adjustment: str = "Against invoice",
    invoice_id: int | None = None,
) -> int:
    db = SessionLocal()
    try:
        note = SupplierCreditNote(
            dealer_setup_id=dealer_id,
            supplier_id=supplier_id,
            purchase_invoice_id=invoice_id,
            reference=reference,
            reason=reason,
            amount=amount,
            taxable_amount=taxable,
            gst_amount=gst,
            adjustment=adjustment,
            note_date=on,
            actor_user_id=owner_id,
        )
        db.add(note)
        db.commit()
        return note.id
    finally:
        db.close()


def _snapshot() -> tuple[int, int, int, str, str]:
    db = SessionLocal()
    try:
        profile = db.query(BusinessProfile).one_or_none()
        return (
            db.query(func.count(BusinessProfile.id)).scalar() or 0,
            db.query(func.count(SalesBill.id)).scalar() or 0,
            db.query(func.count(ActivityLog.id)).scalar() or 0,
            profile.updated_at.isoformat() if profile is not None else "",
            profile.gst_filing if profile is not None else "",
        )
    finally:
        db.close()


def test_monthly_periods_and_default_selection() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        body = owner.get("/api/v1/accounts/gst")
        assert body.status_code == 200, body.text
        payload = body.json()
        assert payload["filing"] == "Monthly"
        assert len(payload["periods"]) == 12
        assert payload["periods"][0]["key"] == "m0"
        today = workshop_today()
        assert payload["periods"][0]["name"] == today.strftime("%B %Y")
        assert payload["period"]["key"] in {row["key"] for row in payload["periods"]}
        chosen = owner.get("/api/v1/accounts/gst", params={"period": "m1"})
        assert chosen.status_code == 200, chosen.text
        assert chosen.json()["period"]["key"] == "m1"
        assert chosen.json()["period"]["open"] is False
    finally:
        owner.close()
        _reset()


def test_quarterly_periods_pmt06_and_balance() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        saved = accounts.put(
            "/api/v1/accounts/gst",
            json={"gst_filing": "Quarterly", "ca_name": "Meera CA", "ca_email": "meera@example.com"},
        )
        assert saved.status_code == 200, saved.text
        dealer_id, owner_id, product_id, _shop = _ids()
        today = workshop_today()
        quarter_start_month = today.month - ((today.month - 1) % 3)
        first = date(today.year, quarter_start_month, 10)
        second = date(today.year, quarter_start_month + 1, 10)
        customer = _customer(dealer_id, "Fleet Buyer", "9876500811", _GSTIN)
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=customer,
            number="INV/Q1",
            on=first,
            name="Fleet Buyer",
            gstin=_GSTIN,
            taxable=Decimal("10000.00"),
            gst=Decimal("1800.00"),
            line_amount=Decimal("10000.00"),
        )
        if second <= today:
            _bill(
                dealer_id=dealer_id,
                owner_id=owner_id,
                product_id=product_id,
                customer_id=customer,
                number="INV/Q2",
                on=second,
                name="Fleet Buyer",
                gstin=_GSTIN,
                taxable=Decimal("5000.00"),
                gst=Decimal("900.00"),
                line_amount=Decimal("5000.00"),
            )
        body = accounts.get("/api/v1/accounts/gst", params={"period": "q0"})
        assert body.status_code == 200, body.text
        payload = body.json()
        assert payload["filing"] == "Quarterly"
        assert len(payload["periods"]) == 6
        assert "–" in payload["periods"][0]["name"]
        assert payload["ca_name"] == "Meera CA"
        pmt = payload["pmt06"]
        assert len(pmt) == 2
        started = [row for row in pmt if row["amount"] is not None]
        assert started
        assert started[0]["amount"] == "1800.00"
        paid = sum(Decimal(row["amount"]) for row in started)
        quarter_gst = Decimal(payload["gstr3b"]["net"])
        assert payload["gstr3b"]["pmt_paid"] == f"{paid:.2f}"
        assert payload["gstr3b"]["balance"] == f"{max(Decimal('0'), quarter_gst - paid):.2f}"
        assert payload["gstr1"]["due_day"] == 13
        assert payload["gstr3b"]["due_day"] == 22
    finally:
        owner.close()
        accounts.close()
        _reset()


def test_b2b_b2c_tax_discount_offer_service_and_hsn() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, product_id, shop = _ids()
        today = workshop_today()
        fleet = _customer(dealer_id, "Fleet Buyer", "9876500821", _GSTIN)
        retail = _customer(dealer_id, "Walk In", "9876500822")
        other = _customer(dealer_id, "Outstation", "9876500823", _OTHER_GSTIN)
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=fleet,
            number="INV/B2B",
            on=today,
            name="Fleet Buyer",
            gstin=_GSTIN,
            taxable=Decimal("9000.00"),
            gst=Decimal("1620.00"),
            discount=Decimal("10"),
            line_amount=Decimal("10000.00"),
        )
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=retail,
            number="INV/B2C",
            on=today,
            name="Walk In",
            gstin="",
            taxable=Decimal("9500.00"),
            gst=Decimal("1710.00"),
            offer=Decimal("500.00"),
            line_amount=Decimal("10000.00"),
        )
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=other,
            number="INV/IGST",
            on=today,
            name="Outstation",
            gstin=_OTHER_GSTIN,
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
            interstate=True,
            line_amount=Decimal("1000.00"),
            quantity=1,
        )
        service_customer = _customer(dealer_id, "Service Only", "9876500824")
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=service_customer,
            number="INV/SVC",
            on=today,
            name="Service Only",
            gstin="",
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
            service_only=True,
            service_amount=Decimal("1000.00"),
        )
        _purchase(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            location_id=shop,
            supplier_name="GST Depot",
            gstin=_GSTIN,
            number="PINV-1",
            on=today,
            taxable=Decimal("4000.00"),
            gst=Decimal("720.00"),
        )
        missing_supplier, _missing_invoice = _purchase(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            location_id=shop,
            supplier_name="GST Missing",
            gstin="",
            number="PINV-2",
            on=today,
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
        )
        later = SessionLocal()
        try:
            supplier = later.get(Supplier, missing_supplier)
            assert supplier is not None
            supplier.gstin = _GSTIN
            later.commit()
        finally:
            later.close()
        category_db = SessionLocal()
        try:
            category = category_db.query(GstCategory).filter(GstCategory.code == "car").one()
            category.rate = Decimal("28.00")
            category_db.commit()
        finally:
            category_db.close()

        body = owner.get("/api/v1/accounts/gst", params={"period": "m0"})
        assert body.status_code == 200, body.text
        payload = body.json()
        assert payload["gstr1"]["b2b_count"] == 2
        assert payload["gstr1"]["b2c_count"] == 2
        assert payload["gstr1"]["bills_used"] == 4
        assert payload["gstr1"]["cancelled"] == 0
        b2b = {row["number"]: row for row in payload["b2b"]}
        assert b2b["INV/B2B"]["taxable"] == "9000.00"
        assert b2b["INV/B2B"]["gst"] == "1620.00"
        assert b2b["INV/B2B"]["cgst"] == "810.00"
        assert b2b["INV/B2B"]["sgst"] == "810.00"
        assert b2b["INV/B2B"]["igst"] == "0.00"
        assert b2b["INV/IGST"]["igst"] == "180.00"
        assert b2b["INV/IGST"]["cgst"] == "0.00"
        rates = {row["rate"]: row for row in payload["b2c"]}
        assert rates["18.00"]["taxable"] == "10500.00"
        assert rates["18.00"]["gst"] == "1890.00"
        assert rates["18.00"]["cgst"] == "945.00"
        hsn = {(row["hsn"], row["rate"]): row for row in payload["hsn"]}
        assert hsn[("40111010", "18.00")]["taxable"] == "19500.00"
        assert hsn[("40111010", "18.00")]["quantity"] == "5"
        assert hsn[("40111010", "18.00")]["unit"] == "NOS"
        assert hsn[("998714", "18.00")]["taxable"] == "1000.00"
        assert hsn[("998714", "18.00")]["unit"] == "OTH"
        assert payload["gstr1"]["taxable"] == "20500.00"
        assert payload["gstr1"]["gst"] == "3690.00"
        itc = {row["supplier"]: row for row in payload["itc"]}
        assert itc["GST Depot"]["gst"] == "720.00"
        assert itc["GST Depot"]["claimable"] is True
        assert itc["GST Missing"]["gstin_missing"] is True
        assert itc["GST Missing"]["claimable"] is False
        assert itc["GST Missing"]["gst"] == "180.00"
        assert payload["itc_breakdown"]["eligible_purchase_gst"] == "720.00"
        assert payload["itc_breakdown"]["non_claimable_gst"] == "180.00"
        assert payload["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert payload["itc_breakdown"]["net_claimable_itc"] == "720.00"
        assert payload["itc_totals"]["gst"] == "720.00"
        assert payload["gstr3b"]["collected"] == "3690.00"
        assert payload["gstr3b"]["purchases"] == "720.00"
        assert payload["gstr3b"]["net"] == "2970.00"
        assert payload["net"]["purchases"] == "720.00"
        assert payload["net"]["payable_igst"] == "180.00"
        kinds = {row["kind"] for row in payload["series"]}
        assert kinds == {"Tyre bill", "Service bill"}
    finally:
        owner.close()
        _reset()


def test_empty_period_invalid_period_and_email() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        empty = owner.get("/api/v1/accounts/gst", params={"period": "m3"})
        assert empty.status_code == 200, empty.text
        payload = empty.json()
        assert payload["gstr1"]["bills_used"] == 0
        assert payload["b2b"] == []
        assert payload["b2c"] == []
        assert payload["hsn"] == []
        assert payload["itc"] == []
        assert payload["gstr3b"]["net"] == "0.00"
        bad = owner.get("/api/v1/accounts/gst", params={"period": "q0"})
        assert bad.status_code == 422
        rejected = owner.put(
            "/api/v1/accounts/gst",
            json={"gst_filing": "Monthly", "ca_name": "CA", "ca_email": "not-an-email"},
        )
        assert rejected.status_code == 422
        assert rejected.json()["detail"] == "That email doesn’t look right."
    finally:
        owner.close()
        _reset()


def test_accounts_allowed_manager_and_counter_forbidden_and_get_is_read_only() -> None:
    _reset()
    accounts = _client("accounts", _ACCOUNTS)
    manager = _client("manager", _MANAGER)
    counter = _client("counter", _COUNTER)
    try:
        before = _snapshot()
        allowed = accounts.get("/api/v1/accounts/gst")
        assert allowed.status_code == 200, allowed.text
        assert manager.get("/api/v1/accounts/gst").status_code == 403
        assert counter.get("/api/v1/accounts/gst").status_code == 403
        assert manager.put(
            "/api/v1/accounts/gst",
            json={"gst_filing": "Monthly", "ca_name": "Nope", "ca_email": ""},
        ).status_code == 403
        after = _snapshot()
        assert after == before
        missing = owner_profile_count()
        assert missing == before[0]
    finally:
        accounts.close()
        manager.close()
        counter.close()
        _reset()


def owner_profile_count() -> int:
    db = SessionLocal()
    try:
        return db.query(func.count(BusinessProfile.id)).scalar() or 0
    finally:
        db.close()


def _books() -> tuple[int, str, int, str, str]:
    db = SessionLocal()
    try:
        profile = db.query(BusinessProfile).one_or_none()
        invoice_gst = db.query(func.coalesce(func.sum(PurchaseInvoice.gst_amount), 0)).scalar() or 0
        note_gst = db.query(func.coalesce(func.sum(SupplierCreditNote.gst_amount), 0)).scalar() or 0
        return (
            db.query(func.count(PurchaseInvoice.id)).scalar() or 0,
            f"{Decimal(invoice_gst):.2f}",
            db.query(func.count(SupplierCreditNote.id)).scalar() or 0,
            f"{Decimal(note_gst):.2f}",
            profile.updated_at.isoformat() if profile is not None else "",
        )
    finally:
        db.close()


def _posted_purchase(
    *,
    gstin: str = _GSTIN,
    number: str = "PINV-ITC",
    on: date | None = None,
    taxable: Decimal = Decimal("4000.00"),
    gst: Decimal = Decimal("720.00"),
    interstate: bool = False,
    supplier_name: str = "GST Depot",
) -> tuple[int, int, int, int]:
    dealer_id, owner_id, product_id, shop = _ids()
    supplier_id, invoice_id = _purchase(
        dealer_id=dealer_id,
        owner_id=owner_id,
        product_id=product_id,
        location_id=shop,
        supplier_name=supplier_name,
        gstin=gstin,
        number=number,
        on=on or workshop_today(),
        taxable=taxable,
        gst=gst,
        interstate=interstate,
    )
    return dealer_id, owner_id, supplier_id, invoice_id


def test_gst_credit_note_reduces_itc_by_stored_gst() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        today = workshop_today()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=today,
            amount=Decimal("1180.00"),
            taxable=Decimal("1000.00"),
            gst=Decimal("100.00"),
            reason="Goods returned",
            reference="CN-STORED",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["eligible_purchase_gst"] == "720.00"
        assert payload["itc_breakdown"]["credit_note_reversals"] == "100.00"
        assert payload["itc_breakdown"]["net_claimable_itc"] == "620.00"
        assert payload["gstr3b"]["purchases"] == "620.00"
        assert payload["net"]["purchases"] == "620.00"
        assert payload["itc_totals"]["gst"] == "620.00"
    finally:
        owner.close()
        _reset()


def test_zero_gst_cash_discount_and_scheme_do_not_change_itc() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        today = workshop_today()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=today,
            amount=Decimal("200.00"),
            taxable=Decimal("0"),
            gst=Decimal("0"),
            reason="Cash discount",
            reference="CN-CASH",
        )
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            on=today,
            amount=Decimal("500.00"),
            taxable=Decimal("0"),
            gst=Decimal("0"),
            reason="Scheme payout",
            reference="CN-SCHEME",
            adjustment="On account",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "720.00"
        assert payload["credit_notes"] == []
    finally:
        owner.close()
        _reset()


def test_partial_credit_note_reverses_only_its_stored_gst() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Short supply",
            reference="CN-PART",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "90.00"
        assert payload["gstr3b"]["purchases"] == "630.00"
        assert payload["itc"][0]["gst"] == "720.00"
    finally:
        owner.close()
        _reset()


def test_credit_note_in_another_period_does_not_change_selected_period() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        today = workshop_today()
        previous = date(today.year, today.month, 1) - timedelta(days=1)
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase(on=today)
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=previous,
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Rate difference",
            reference="CN-OLD",
        )
        current = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        earlier = owner.get("/api/v1/accounts/gst", params={"period": "m1"}).json()
        assert current["gstr3b"]["purchases"] == "720.00"
        assert current["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert earlier["itc_breakdown"]["credit_note_reversals"] == "90.00"
        assert earlier["gstr3b"]["purchases"] == "-90.00"
    finally:
        owner.close()
        _reset()


def test_credit_note_after_workshop_date_is_excluded_from_open_period() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today() + timedelta(days=1),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Billing error",
            reference="CN-FUTURE",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["period"]["open"] is True
        assert payload["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "720.00"
    finally:
        owner.close()
        _reset()


def test_credit_note_payment_is_not_deducted_twice() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        today = workshop_today()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=today,
            amount=Decimal("1180.00"),
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
            reason="Goods returned",
            reference="CN-PAY",
        )
        db = SessionLocal()
        try:
            invoice = db.get(PurchaseInvoice, invoice_id)
            assert invoice is not None
            invoice.paid_amount = Decimal("1180.00")
            db.add(
                SupplierPayment(
                    invoice_id=invoice_id,
                    amount=Decimal("1180.00"),
                    mode="Credit note",
                    reference="CN-PAY",
                    paid_on=today,
                    actor_user_id=owner_id,
                )
            )
            db.commit()
        finally:
            db.close()
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "180.00"
        assert payload["gstr3b"]["purchases"] == "540.00"
    finally:
        owner.close()
        _reset()


def test_duplicate_credit_note_references_are_counted_by_id() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        today = workshop_today()
        first = _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=today,
            amount=Decimal("295.00"),
            taxable=Decimal("250.00"),
            gst=Decimal("45.00"),
            reason="Wrong item supplied",
            reference="CN-DUP",
        )
        second = _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=today,
            amount=Decimal("295.00"),
            taxable=Decimal("250.00"),
            gst=Decimal("45.00"),
            reason="Wrong item supplied",
            reference="CN-DUP",
        )
        assert first != second
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "90.00"
        assert payload["gstr3b"]["purchases"] == "630.00"
        assert sorted(row["id"] for row in payload["credit_notes"]) == [first, second]
    finally:
        owner.close()
        _reset()


def test_missing_gstin_invoice_stays_visible_and_out_of_claimable_itc() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        _posted_purchase(gstin="", number="PINV-NOGST", supplier_name="GST Missing", taxable=Decimal("1000.00"), gst=Decimal("180.00"))
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        row = payload["itc"][0]
        assert row["supplier"] == "GST Missing"
        assert row["gstin_missing"] is True
        assert row["claimable"] is False
        assert row["gst"] == "180.00"
        assert payload["itc_breakdown"]["non_claimable_gst"] == "180.00"
        assert payload["itc_breakdown"]["eligible_purchase_gst"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "0.00"
        assert payload["net"]["purchases"] == "0.00"
        assert payload["gstr3b"]["net"] == "0.00"
    finally:
        owner.close()
        _reset()


def test_credit_note_against_non_claimable_invoice_does_not_reverse_itc() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase(
            gstin="",
            number="PINV-NOGST",
            supplier_name="GST Missing",
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
        )
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Goods returned",
            reference="CN-NOGST",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "0.00"
        assert payload["credit_notes"][0]["reversed"] is False
    finally:
        owner.close()
        _reset()


def test_intrastate_linked_credit_note_splits_cgst_and_sgst() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase(gst=Decimal("720.00"))
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.01"),
            taxable=Decimal("490.00"),
            gst=Decimal("100.01"),
            reason="Damaged in transit",
            reference="CN-INTRA",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        half = money(Decimal("100.01") / 2)
        rest = money(Decimal("100.01") - half)
        assert payload["net"]["purchase_cgst"] == f"{money(Decimal('360.00') - half):.2f}"
        assert payload["net"]["purchase_sgst"] == f"{money(Decimal('360.00') - rest):.2f}"
        assert payload["net"]["purchase_igst"] == "0.00"
        assert payload["net"]["purchases"] == "619.99"
        assert money(Decimal(payload["net"]["purchase_cgst"]) + Decimal(payload["net"]["purchase_sgst"])) == Decimal("619.99")
    finally:
        owner.close()
        _reset()


def test_interstate_linked_credit_note_reverses_igst() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase(
            gstin=_OTHER_GSTIN,
            interstate=True,
            number="PINV-IGST",
        )
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Goods returned",
            reference="CN-IGST",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["net"]["purchase_igst"] == "630.00"
        assert payload["net"]["purchase_cgst"] == "0.00"
        assert payload["net"]["purchase_sgst"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "630.00"
    finally:
        owner.close()
        _reset()


def test_unlinked_on_account_note_uses_supplier_gstin() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, _invoice_id = _posted_purchase()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Rate difference",
            reference="CN-OPEN",
            adjustment="On account",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "90.00"
        assert payload["gstr3b"]["purchases"] == "630.00"
        assert payload["net"]["purchase_cgst"] == "315.00"
        assert payload["net"]["purchase_sgst"] == "315.00"
    finally:
        owner.close()
        _reset()


def test_linked_on_account_note_keeps_invoice_relationship() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        db = SessionLocal()
        try:
            supplier = db.get(Supplier, supplier_id)
            assert supplier is not None
            supplier.gstin = ""
            db.commit()
        finally:
            db.close()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Billing error",
            reference="CN-RECLASS",
            adjustment="On account",
        )
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "90.00"
        assert payload["gstr3b"]["purchases"] == "630.00"
        assert payload["credit_notes"][0]["reversed"] is True
    finally:
        owner.close()
        _reset()


def test_credit_note_from_another_workshop_is_excluded() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        db = SessionLocal()
        foreign_id = None
        refused = False
        try:
            other = DealerSetup(status="completed")
            db.add(other)
            db.flush()
            foreign_id = other.id
            note = SupplierCreditNote(
                dealer_setup_id=foreign_id,
                supplier_id=supplier_id,
                purchase_invoice_id=invoice_id,
                reference="CN-OTHER",
                reason="Goods returned",
                amount=Decimal("590.00"),
                taxable_amount=Decimal("500.00"),
                gst_amount=Decimal("90.00"),
                adjustment="Against invoice",
                note_date=workshop_today(),
                actor_user_id=owner_id,
            )
            db.add(note)
            db.commit()
            foreign_id = note.id
        except Exception:
            db.rollback()
            refused = True
            foreign_id = None
        finally:
            db.close()
        payload = owner.get("/api/v1/accounts/gst", params={"period": "m0"}).json()
        assert payload["itc_breakdown"]["credit_note_reversals"] == "0.00"
        assert payload["gstr3b"]["purchases"] == "720.00"
        assert all(row["reference"] != "CN-OTHER" for row in payload["credit_notes"])
        if refused:
            check = SessionLocal()
            try:
                assert check.query(func.count(DealerSetup.id)).scalar() == 1
            finally:
                check.close()
        else:
            assert foreign_id is not None
    finally:
        cleanup = SessionLocal()
        try:
            cleanup.execute(text("DELETE FROM supplier_credit_notes WHERE reference = 'CN-OTHER'"))
            cleanup.execute(
                text("DELETE FROM dealer_setups WHERE id <> :dealer_id"),
                {"dealer_id": dealer_id},
            )
            cleanup.commit()
        finally:
            cleanup.close()
        owner.close()
        _reset()


def test_net_itc_is_shared_by_gstr3b_and_quarterly_payments() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        saved = accounts.put(
            "/api/v1/accounts/gst",
            json={"gst_filing": "Quarterly", "ca_name": "", "ca_email": ""},
        )
        assert saved.status_code == 200, saved.text
        today = workshop_today()
        quarter_start_month = today.month - ((today.month - 1) % 3)
        on = today if today.month == quarter_start_month else date(today.year, quarter_start_month, 10)
        dealer_id, owner_id, product_id, _shop = _ids()
        customer = _customer(dealer_id, "Fleet Buyer", "9876500831", _GSTIN)
        _bill(
            dealer_id=dealer_id,
            owner_id=owner_id,
            product_id=product_id,
            customer_id=customer,
            number="INV/QITC",
            on=on,
            name="Fleet Buyer",
            gstin=_GSTIN,
            taxable=Decimal("10000.00"),
            gst=Decimal("1800.00"),
            line_amount=Decimal("10000.00"),
        )
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase(on=on, number="PINV-Q")
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=on,
            amount=Decimal("1180.00"),
            taxable=Decimal("1000.00"),
            gst=Decimal("180.00"),
            reason="Goods returned",
            reference="CN-Q",
        )
        payload = accounts.get("/api/v1/accounts/gst", params={"period": "q0"}).json()
        assert payload["itc_breakdown"]["net_claimable_itc"] == "540.00"
        assert payload["gstr3b"]["purchases"] == "540.00"
        assert payload["net"]["purchases"] == "540.00"
        assert payload["gstr3b"]["net"] == "1260.00"
        started = [row for row in payload["pmt06"] if row["amount"] is not None]
        month_name = on.strftime("%B %Y")
        month_row = next(row for row in started if row["period"] == month_name)
        assert month_row["amount"] == "1260.00"
        paid = sum(Decimal(row["amount"]) for row in started)
        assert payload["gstr3b"]["pmt_paid"] == f"{paid:.2f}"
        assert payload["gstr3b"]["balance"] == f"{max(Decimal('0'), Decimal(payload['gstr3b']['net']) - paid):.2f}"
    finally:
        owner.close()
        accounts.close()
        _reset()


def test_gst_get_does_not_modify_invoices_credit_notes_or_profiles() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        dealer_id, owner_id, supplier_id, invoice_id = _posted_purchase()
        _credit(
            dealer_id=dealer_id,
            owner_id=owner_id,
            supplier_id=supplier_id,
            invoice_id=invoice_id,
            on=workshop_today(),
            amount=Decimal("590.00"),
            taxable=Decimal("500.00"),
            gst=Decimal("90.00"),
            reason="Goods returned",
            reference="CN-READ",
        )
        before = _books()
        response = owner.get("/api/v1/accounts/gst", params={"period": "m0"})
        assert response.status_code == 200, response.text
        assert _books() == before
    finally:
        owner.close()
        _reset()
