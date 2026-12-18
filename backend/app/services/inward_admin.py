"""Supplier invoices, payments, credit notes, and the lots they post."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.locations import assert_location, visible_location_ids
from app.models.access import Location, User
from app.models.inventory import (
    EXPENSE_HEADS,
    CashExpense,
    InvoiceDocument,
    PurchaseInvoice,
    PurchaseLine,
    SupplierCreditNote,
    SupplierPayment,
)
from app.models.products import BrandDiscount, CatalogueBrand, GstCategory, GstRateHistory, Product, Scheme, TyreSize
from app.models.settings import BusinessProfile, Supplier
from app.schemas.inward import CreditNoteIn, ExpenseIn, PaymentIn, PurchaseInvoiceIn
from app.services.auth import _record, _workshop_id
from app.services.inventory import (
    grouped_gst,
    is_interstate,
    line_unit_cost,
    money,
    parse_dot,
    purchase_measure,
    receive_lot,
)
from app.services.product_cost import applies
from app.services.products_admin import _fmt, _scheme_item, ensure_catalogue

_GST_REASONS = {
    "Rate difference",
    "Billing error",
    "Goods returned",
    "Short supply",
    "Damaged in transit",
    "Wrong item supplied",
}
_REASONS = (
    (
        "Discounts and schemes",
        (
            "Cash discount",
            "Quarterly turnover discount",
            "Yearly turnover discount",
            "Scheme payout",
            "SKU incentive",
            "Free goods (after bill)",
            "Target achievement bonus",
        ),
    ),
    ("Price", ("Price drop on stock", "Rate difference", "Billing error")),
    ("Goods", ("Goods returned", "Short supply", "Damaged in transit", "Wrong item supplied")),
    ("Claims and support", ("Warranty claim", "Display and promotion support", "Freight reimbursement", "Other")),
)
_DUPLICATE = "This supplier already has invoice {number}."


def read_board(db: Session, actor: User, message: str | None = None) -> dict:
    workshop_id = actor.dealer_setup_id
    ensure_catalogue(db, workshop_id)
    return _board(db, actor, workshop_id, message)


def post_invoice(db: Session, actor: User, payload: PurchaseInvoiceIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    ensure_catalogue(db, workshop_id)
    number = payload.invoice_number.strip()
    key = payload.idempotency_key.strip()
    if key:
        replay = (
            db.query(PurchaseInvoice)
            .filter(PurchaseInvoice.dealer_setup_id == workshop_id, PurchaseInvoice.idempotency_key == key)
            .one_or_none()
        )
        if replay is not None:
            return _board(db, actor, workshop_id, "That invoice was already posted.")
    if not number:
        raise AuthFailure(422, "Enter the invoice number.")
    if not payload.lines:
        raise AuthFailure(422, "Add at least one line.")
    if payload.purchase_order_id is not None and any(line.purchase_order_line_id is None for line in payload.lines):
        raise AuthFailure(422, "Each received line must name its purchase-order line.")
    if payload.purchase_order_id is None and any(line.purchase_order_line_id is not None for line in payload.lines):
        raise AuthFailure(422, "A purchase-order line needs its purchase order.")
    supplier = _supplier(db, workshop_id, payload.supplier_id)
    home = _home_gstin(db, workshop_id)
    prepared = [_prepare_line(db, actor, workshop_id, supplier, line, payload.invoice_date) for line in payload.lines]
    brand_ids = {row["brand_id"] for row in prepared}
    if len(brand_ids) != 1:
        raise AuthFailure(422, "An invoice is for one brand.")
    brand = prepared[0]["brand"]
    taken = (
        db.query(PurchaseInvoice.id)
        .filter(
            PurchaseInvoice.dealer_setup_id == workshop_id,
            PurchaseInvoice.supplier_id == supplier.id,
            func.lower(PurchaseInvoice.invoice_number) == number.lower(),
        )
        .first()
    )
    if taken is not None:
        raise AuthFailure(409, _DUPLICATE.format(number=number))
    interstate = is_interstate(home, supplier.gstin)
    for row in prepared:
        row.update(_tax_split(row["taxable"], row["gst_rate"], interstate))
    taxable = money(sum((row["taxable"] for row in prepared), Decimal("0")))
    cgst_amount = money(sum((row["cgst"] for row in prepared), Decimal("0")))
    sgst_amount = money(sum((row["sgst"] for row in prepared), Decimal("0")))
    igst_amount = money(sum((row["igst"] for row in prepared), Decimal("0")))
    gst_amount = money(cgst_amount + sgst_amount + igst_amount)
    total = money(taxable + gst_amount)
    due = payload.due_date or (payload.invoice_date + timedelta(days=supplier.credit_days))
    document = None
    if payload.document_id is not None:
        document = (
            db.query(InvoiceDocument)
            .filter(InvoiceDocument.id == payload.document_id, InvoiceDocument.dealer_setup_id == workshop_id)
            .one_or_none()
        )
        if document is None:
            raise AuthFailure(404, "That invoice file was not found.")
        if document.purchase_invoice_id is not None:
            raise AuthFailure(409, "That invoice file is already posted.")
    invoice = PurchaseInvoice(
        dealer_setup_id=workshop_id,
        supplier_id=supplier.id,
        invoice_number=number,
        invoice_date=payload.invoice_date,
        due_date=due,
        brand_code=brand.code,
        location_id=prepared[0]["location"].id,
        taxable_amount=taxable,
        gst_amount=gst_amount,
        total_amount=total,
        paid_amount=total if payload.paid_now else Decimal("0"),
        paid_on=payload.invoice_date if payload.paid_now else None,
        cash_discount_percent=_cash_percent(
            db,
            workshop_id,
            brand.id,
            prepared[0]["product"].id,
            prepared[0]["size"],
            payload.invoice_date,
        ),
        interstate=interstate,
        posted_by=actor.id,
        purchase_order_id=payload.purchase_order_id,
        document_id=document.id if document is not None else None,
        idempotency_key=key or None,
        supplier_gstin=supplier.gstin or "",
        cgst_amount=cgst_amount,
        sgst_amount=sgst_amount,
        igst_amount=igst_amount,
    )
    db.add(invoice)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, _DUPLICATE.format(number=number)) from exc
    quantity = 0
    receipts: list[tuple[int, int]] = []
    for row in prepared:
        line = PurchaseLine(
            invoice_id=invoice.id,
            product_id=row["product"].id,
            location_id=row["location"].id,
            description=row["description"],
            quantity=row["quantity"],
            rate=row["rate"],
            trade_percent=row["trade_percent"],
            gst_rate=row["gst_rate"],
            taxable_amount=row["taxable"],
            unit_cost=row["unit_cost"],
            dot=row["dot"],
            purchase_order_line_id=row["purchase_order_line_id"],
            hsn=row["hsn"],
            cgst_amount=row["cgst"],
            sgst_amount=row["sgst"],
            igst_amount=row["igst"],
        )
        db.add(line)
        db.flush()
        receive_lot(
            db,
            workshop_id=workshop_id,
            product_id=row["product"].id,
            location_id=row["location"].id,
            source="purchase",
            purchase_line_id=line.id,
            quantity=row["quantity"],
            unit_cost=row["unit_cost"],
            dot=row["dot"],
            received_on=payload.invoice_date,
            actor_id=actor.id,
            note=f"{supplier.name} {number}",
        )
        quantity += row["quantity"]
        if row["purchase_order_line_id"] is not None:
            receipts.append((row["purchase_order_line_id"], row["quantity"]))
    if document is not None:
        document.purchase_invoice_id = invoice.id
    if payload.purchase_order_id is not None:
        from app.services.orders_admin import apply_purchase_receipt

        apply_purchase_receipt(db, actor, invoice, receipts)
    if payload.paid_now and total > 0:
        db.add(
            SupplierPayment(
                invoice_id=invoice.id,
                amount=total,
                mode="Bank transfer",
                reference="Paid with the invoice",
                paid_on=payload.invoice_date,
                actor_user_id=actor.id,
            )
        )
    _record(
        db,
        workshop_id,
        "inward.posted",
        f"Posted {quantity} tyres on {supplier.name} {number}",
        actor_id=actor.id,
        subject_id=None,
    )
    return _board(db, actor, workshop_id, f"{quantity} tyres posted to stock · invoice added, due {_fmt(due)}")


def record_payment(db: Session, actor: User, invoice_id: int, payload: PaymentIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    invoice = _visible_invoice(db, actor, workshop_id, invoice_id)
    if payload.amount <= 0:
        raise AuthFailure(422, "Enter the amount received.")
    balance = invoice.total_amount - invoice.paid_amount
    if balance < 1:
        raise AuthFailure(422, "This invoice is already paid.")
    applied = money(min(payload.amount, balance))
    if applied <= 0:
        raise AuthFailure(422, "This invoice is already paid.")
    invoice.paid_amount = money(invoice.paid_amount + applied)
    invoice.paid_on = date.today()
    db.add(
        SupplierPayment(
            invoice_id=invoice.id,
            amount=applied,
            mode=payload.mode,
            reference=payload.reference.strip(),
            paid_on=date.today(),
            actor_user_id=actor.id,
        )
    )
    supplier = db.get(Supplier, invoice.supplier_id)
    name = supplier.name if supplier is not None else "supplier"
    _record(
        db,
        workshop_id,
        "inward.payment_recorded",
        f"Payment {applied} on {invoice.invoice_number}",
        actor_id=actor.id,
        subject_id=None,
    )
    return _board(db, actor, workshop_id, f"Payment recorded: ₹{int(applied)} to {name}" if applied == applied.to_integral_value() else f"Payment recorded: ₹{applied} to {name}")


def record_credit_note(db: Session, actor: User, payload: CreditNoteIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    if payload.amount <= 0:
        raise AuthFailure(422, "Enter the credit note amount.")
    reason = payload.reason.strip()
    known = {item for _group, items in _REASONS for item in items}
    if reason not in known:
        raise AuthFailure(422, "Choose a reason from the list.")
    supplier = _supplier(db, workshop_id, payload.supplier_id)
    invoice = None
    adjustment = payload.adjustment
    if adjustment == "Against invoice":
        if payload.purchase_invoice_id is None:
            raise AuthFailure(422, "Pick the invoice, or use it On account.")
        invoice = _visible_invoice(db, actor, workshop_id, payload.purchase_invoice_id)
        if invoice.supplier_id != supplier.id:
            raise AuthFailure(422, "Pick the invoice, or use it On account.")
    amount = money(payload.amount)
    if reason in _GST_REASONS:
        gst = money(amount - amount / Decimal("1.18"))
        taxable = money(amount - gst)
    else:
        gst = Decimal("0")
        taxable = Decimal("0")
    applied = Decimal("0")
    if invoice is not None:
        balance = invoice.total_amount - invoice.paid_amount
        applied = money(min(amount, max(Decimal("0"), balance)))
        if applied > 0:
            invoice.paid_amount = money(invoice.paid_amount + applied)
            invoice.paid_on = date.today()
            db.add(
                SupplierPayment(
                    invoice_id=invoice.id,
                    amount=applied,
                    mode="Credit note",
                    reference=payload.reference.strip() or "—",
                    paid_on=date.today(),
                    actor_user_id=actor.id,
                )
            )
        if applied < amount:
            adjustment = "On account"
    scheme = None
    if payload.scheme_id is not None:
        scheme = (
            db.query(Scheme)
            .filter(Scheme.id == payload.scheme_id, Scheme.dealer_setup_id == workshop_id)
            .one_or_none()
        )
        if scheme is None:
            raise AuthFailure(404, "That scheme was not found.")
        scheme.received = money(scheme.received + amount)
    db.add(
        SupplierCreditNote(
            dealer_setup_id=workshop_id,
            supplier_id=supplier.id,
            purchase_invoice_id=invoice.id if invoice is not None else None,
            scheme_id=scheme.id if scheme is not None else None,
            reference=payload.reference.strip() or "—",
            reason=reason,
            amount=amount,
            taxable_amount=taxable,
            gst_amount=gst,
            adjustment=adjustment,
            note_date=date.today(),
            actor_user_id=actor.id,
        )
    )
    _record(
        db,
        workshop_id,
        "inward.credit_note_recorded",
        f"Credit note {amount} from {supplier.name}",
        actor_id=actor.id,
        subject_id=None,
    )
    return _board(db, actor, workshop_id, f"Credit note saved · ₹{int(amount) if amount == amount.to_integral_value() else amount} from {supplier.name}")


def add_expense(db: Session, actor: User, payload: ExpenseIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    if payload.amount <= 0:
        raise AuthFailure(422, "Enter the amount.")
    amount = money(payload.amount)
    db.add(
        CashExpense(
            dealer_setup_id=workshop_id,
            head=payload.head,
            amount=amount,
            note=payload.note.strip(),
            spent_on=date.today(),
            actor_user_id=actor.id,
        )
    )
    _record(db, workshop_id, "inward.expense_added", f"Cash expense {amount}", actor_id=actor.id, subject_id=None)
    shown = int(amount) if amount == amount.to_integral_value() else amount
    return _board(db, actor, workshop_id, f"Expense added · ₹{shown} from cash")


def _prepare_line(db: Session, actor: User, workshop_id: int, supplier: Supplier, line, on: date) -> dict:
    if line.quantity < 1:
        raise AuthFailure(422, "Enter a quantity of at least 1.")
    if line.rate < 0:
        raise AuthFailure(422, "The rate cannot be negative.")
    if line.trade_percent < 0 or line.trade_percent > 100:
        raise AuthFailure(422, "Trade discount must be between 0 and 100.")
    product = (
        db.query(Product)
        .filter(Product.id == line.product_id, Product.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if product is None:
        raise AuthFailure(404, "That product was not found.")
    if not product.is_active:
        raise AuthFailure(422, "That product is inactive.")
    brand = db.get(CatalogueBrand, product.brand_id)
    size = db.get(TyreSize, product.size_id)
    gst = (
        db.query(GstCategory)
        .filter(GstCategory.dealer_setup_id == workshop_id, GstCategory.code == product.gst_code)
        .one_or_none()
    )
    if brand is None or size is None or gst is None:
        raise AuthFailure(404, "That product was not found.")
    if supplier.brands and brand.code not in supplier.brands:
        raise AuthFailure(422, "This supplier does not sell that brand.")
    location = assert_location(db, actor, line.location_id)
    dot = parse_dot(line.dot, on=on, size=size.label)
    rate = money(line.rate)
    trade = money(line.trade_percent)
    unit = line_unit_cost(product.id, size.label, rate, trade, on)
    taxable = money(unit * line.quantity)
    configured_rate, configured_hsn = _gst_on(db, gst, on)
    gst_rate = configured_rate if line.gst_rate is None else money(line.gst_rate)
    if gst_rate < 0 or gst_rate > 40:
        raise AuthFailure(422, "GST rate must be between 0 and 40.")
    hsn = line.hsn.strip() or configured_hsn
    return {
        "product": product,
        "brand": brand,
        "brand_id": brand.id,
        "size": size.label,
        "location": location,
        "description": line.description.strip(),
        "quantity": line.quantity,
        "rate": rate,
        "trade_percent": trade,
        "gst_rate": gst_rate,
        "hsn": hsn,
        "taxable": taxable,
        "unit_cost": unit,
        "dot": dot,
        "purchase_order_line_id": line.purchase_order_line_id,
    }


def _gst_on(db: Session, category: GstCategory, on: date) -> tuple[Decimal, str]:
    """Use the rate that was in force on the invoice date. Later master changes stay off old invoices."""
    history = (
        db.query(GstRateHistory)
        .filter(GstRateHistory.category_id == category.id, GstRateHistory.replaced_on > on)
        .order_by(GstRateHistory.replaced_on, GstRateHistory.id)
        .first()
    )
    if history is not None:
        return money(history.rate), history.hsn
    return money(category.rate), category.hsn


def _tax_split(taxable: Decimal, rate: Decimal, interstate: bool) -> dict:
    gst = money(taxable * rate / Decimal("100"))
    if interstate:
        return {"cgst": Decimal("0.00"), "sgst": Decimal("0.00"), "igst": gst}
    cgst = money(gst / 2)
    return {"cgst": cgst, "sgst": money(gst - cgst), "igst": Decimal("0.00")}


def _supplier(db: Session, workshop_id: int, supplier_id: int) -> Supplier:
    supplier = (
        db.query(Supplier)
        .filter(Supplier.id == supplier_id, Supplier.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if supplier is None:
        raise AuthFailure(422, "Enter the supplier.")
    return supplier


def _home_gstin(db: Session, workshop_id: int) -> str:
    profile = db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one_or_none()
    return profile.gstin if profile is not None else ""


def _cash_percent(db: Session, workshop_id: int, brand_id: int, product_id: int, size: str, on: date) -> Decimal:
    rows = (
        db.query(BrandDiscount)
        .filter(
            BrandDiscount.dealer_setup_id == workshop_id,
            BrandDiscount.brand_id == brand_id,
            BrandDiscount.kind == "cash",
            BrandDiscount.unit == "%",
            BrandDiscount.mode == "on",
        )
        .all()
    )
    for row in rows:
        if applies(
            {"applies_to": row.applies_to, "starts_on": row.starts_on, "ends_on": row.ends_on},
            product_id=product_id,
            size=size,
            today=on,
        ):
            return money(row.value)
    return Decimal("0")


def _visible_invoice(db: Session, actor: User, workshop_id: int, invoice_id: int) -> PurchaseInvoice:
    invoice = (
        db.query(PurchaseInvoice)
        .filter(PurchaseInvoice.id == invoice_id, PurchaseInvoice.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if invoice is None:
        raise AuthFailure(404, "That invoice was not found.")
    visible = set(visible_location_ids(db, actor))
    locations = [row[0] for row in db.query(PurchaseLine.location_id).filter(PurchaseLine.invoice_id == invoice.id).all()]
    if not locations or any(location_id not in visible for location_id in locations):
        raise AuthFailure(403, "You can't open this.")
    return invoice


def _status(invoice: PurchaseInvoice, today: date) -> str:
    if invoice.paid_amount >= invoice.total_amount - 1:
        return "Paid"
    if invoice.due_date < today:
        return "Overdue"
    return "Due"


def _board(db: Session, actor: User, workshop_id: int, message: str | None) -> dict:
    db.flush()
    today = date.today()
    visible = set(visible_location_ids(db, actor))
    invoices = (
        db.query(PurchaseInvoice)
        .filter(PurchaseInvoice.dealer_setup_id == workshop_id)
        .order_by(PurchaseInvoice.invoice_date.desc(), PurchaseInvoice.id.desc())
        .all()
    )
    invoice_ids = [row.id for row in invoices]
    lines = db.query(PurchaseLine).filter(PurchaseLine.invoice_id.in_(invoice_ids)).all() if invoice_ids else []
    lines_by_invoice: dict[int, list[PurchaseLine]] = {}
    for line in lines:
        lines_by_invoice.setdefault(line.invoice_id, []).append(line)
    suppliers = {
        row.id: row
        for row in db.query(Supplier).filter(Supplier.dealer_setup_id == workshop_id).all()
    }
    brands = {
        row.code: row
        for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id).all()
    }
    locations = {
        row.id: row
        for row in db.query(Location).filter(Location.dealer_setup_id == workshop_id, Location.is_active.is_(True)).all()
    }
    items = []
    for invoice in invoices:
        own = lines_by_invoice.get(invoice.id, [])
        if not own or any(line.location_id not in visible for line in own):
            continue
        status = _status(invoice, today)
        balance = float(money(invoice.total_amount - invoice.paid_amount))
        prompt = 0.0
        if status != "Paid" and today <= invoice.invoice_date + timedelta(days=7) and invoice.cash_discount_percent:
            prompt = float(money((invoice.total_amount / Decimal("1.18")) * invoice.cash_discount_percent / Decimal("100")))
        brand = brands.get(invoice.brand_code)
        place = locations.get(invoice.location_id)
        supplier = suppliers.get(invoice.supplier_id)
        items.append(
            {
                "id": invoice.id,
                "supplier_id": invoice.supplier_id,
                "supplier_name": supplier.name if supplier is not None else "",
                "brand_code": invoice.brand_code,
                "brand_name": brand.name if brand is not None else invoice.brand_code,
                "brand_color": brand.color if brand is not None else "#579bfc",
                "invoice_number": invoice.invoice_number,
                "invoice_date": invoice.invoice_date,
                "due_date": invoice.due_date,
                "location_name": place.name if place is not None else "",
                "quantity": sum(line.quantity for line in own),
                "taxable": float(invoice.taxable_amount),
                "gst": float(invoice.gst_amount),
                "total": float(invoice.total_amount),
                "paid": float(invoice.paid_amount),
                "balance": balance,
                "paid_on": invoice.paid_on,
                "status": status,
                "cash_discount_percent": float(invoice.cash_discount_percent),
                "interstate": invoice.interstate,
                "prompt_save": prompt,
                "purchase_order_id": invoice.purchase_order_id,
                "purchase_order_number": None,
            }
        )
    order_ids = [row["purchase_order_id"] for row in items if row["purchase_order_id"]]
    if order_ids:
        from app.models.orders import PurchaseOrder

        numbers = {
            row.id: row.number
            for row in db.query(PurchaseOrder).filter(PurchaseOrder.id.in_(order_ids)).all()
        }
        for row in items:
            if row["purchase_order_id"]:
                row["purchase_order_number"] = numbers.get(row["purchase_order_id"])
    open_rows = [row for row in items if row["status"] != "Paid"]
    overdue = [row for row in open_rows if row["status"] == "Overdue"]
    soon = [
        row
        for row in open_rows
        if row["status"] == "Due" and row["due_date"] <= today + timedelta(days=7)
    ]
    discount_rows = [row for row in open_rows if today <= row["invoice_date"] + timedelta(days=7)]
    notes = (
        db.query(SupplierCreditNote)
        .filter(SupplierCreditNote.dealer_setup_id == workshop_id)
        .order_by(SupplierCreditNote.note_date.desc(), SupplierCreditNote.id.desc())
        .all()
    )
    note_items = []
    kept = Decimal("0")
    for note in notes:
        supplier = suppliers.get(note.supplier_id)
        brand_name = ""
        if note.purchase_invoice_id is not None:
            match = next((row for row in items if row["id"] == note.purchase_invoice_id), None)
            brand_name = match["brand_name"] if match is not None else ""
        against = "—"
        if note.purchase_invoice_id is not None:
            match = next((row for row in invoices if row.id == note.purchase_invoice_id), None)
            against = match.invoice_number if match is not None else "—"
        elif note.scheme_id is not None:
            against = "Scheme"
        if note.adjustment == "On account":
            kept += note.amount
        note_items.append(
            {
                "id": note.id,
                "supplier_name": supplier.name if supplier is not None else "",
                "brand_name": brand_name,
                "reference": note.reference,
                "reason": note.reason,
                "against": against,
                "taxable": float(note.taxable_amount),
                "gst": float(note.gst_amount),
                "amount": float(note.amount),
                "adjustment": note.adjustment,
                "note_date": note.note_date,
            }
        )
    expected = _expected(db, workshop_id, today, brands, suppliers, invoices)
    products = _product_options(db, workshop_id, today)
    return {
        "invoices": items,
        "kpis": {
            "open_balance": float(money(sum(row["balance"] for row in open_rows))),
            "open_count": len(open_rows),
            "overdue_balance": float(money(sum(row["balance"] for row in overdue))),
            "overdue_count": len(overdue),
            "due_soon_balance": float(money(sum(row["balance"] for row in soon))),
            "due_soon_count": len(soon),
            "cash_discount": float(money(sum(row["prompt_save"] for row in discount_rows))),
            "cash_discount_count": len(discount_rows),
        },
        "credit_notes": note_items,
        "expected": expected,
        "expected_late": sum(1 for row in expected if row["late_days"] > 0),
        "kept_on_account": float(money(kept)),
        "suppliers": [
            {
                "id": row.id,
                "name": row.name,
                "gstin": row.gstin,
                "credit_days": row.credit_days,
                "brands": list(row.brands or []),
            }
            for row in suppliers.values()
        ],
        "locations": [
            {"id": row.id, "name": row.name, "location_type": row.location_type}
            for row in locations.values()
            if row.id in visible
        ],
        "products": products,
        "reasons": [
            {"group": group, "items": [{"name": name, "with_gst": name in _GST_REASONS} for name in names]}
            for group, names in _REASONS
        ],
        "expense_heads": list(EXPENSE_HEADS),
        "home_gstin": _home_gstin(db, workshop_id),
        "message": message,
    }


def _expected(db: Session, workshop_id: int, today: date, brands: dict, suppliers: dict, invoices: list) -> list[dict]:
    schemes = db.query(Scheme).filter(Scheme.dealer_setup_id == workshop_id).order_by(Scheme.id).all()
    brand_by_id = {row.id: row for row in brands.values()}
    rows = []
    for scheme in schemes:
        brand = brand_by_id.get(scheme.brand_id)
        if brand is None:
            continue
        achieved = purchase_measure(db, workshop_id, brand.id, scheme.target_type, scheme.starts_on, scheme.ends_on)
        view = _scheme_item(scheme, brand, today, achieved)
        if not view["closed"] or view["to_come"] <= 0:
            continue
        supplier = _supplier_for_brand(brand.code, suppliers, invoices)
        rows.append(
            {
                "supplier_id": supplier.id if supplier is not None else None,
                "supplier_name": supplier.name if supplier is not None else brand.name,
                "brand_code": brand.code,
                "brand_name": brand.name,
                "reason": "Scheme payout",
                "detail": f"{scheme.name}",
                "amount": float(money(view["to_come"])),
                "expected_by": scheme.ends_on + timedelta(days=30),
                "late_days": max(0, (today - (scheme.ends_on + timedelta(days=30))).days),
                "scheme_id": scheme.id,
                "invoice_id": None,
            }
        )
    rows.sort(key=lambda row: row["expected_by"])
    return rows


def _supplier_for_brand(code: str, suppliers: dict, invoices: list) -> Supplier | None:
    for invoice in invoices:
        if invoice.brand_code == code:
            return suppliers.get(invoice.supplier_id)
    for supplier in suppliers.values():
        if code in (supplier.brands or []):
            return supplier
    return None


def _product_options(db: Session, workshop_id: int, today: date) -> list[dict]:
    products = (
        db.query(Product)
        .filter(Product.dealer_setup_id == workshop_id, Product.is_active.is_(True))
        .order_by(Product.id)
        .all()
    )
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id).all()}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id).all()}
    gst = {row.code: row for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id).all()}
    discounts = (
        db.query(BrandDiscount)
        .filter(BrandDiscount.dealer_setup_id == workshop_id, BrandDiscount.kind == "trade", BrandDiscount.unit == "%")
        .all()
    )
    options = []
    for product in products:
        brand = brands.get(product.brand_id)
        size = sizes.get(product.size_id)
        category = gst.get(product.gst_code)
        if brand is None or size is None or category is None:
            continue
        trade = Decimal("0")
        for discount in discounts:
            if discount.brand_id != brand.id or discount.mode != "on":
                continue
            if applies(
                {"applies_to": discount.applies_to, "starts_on": discount.starts_on, "ends_on": discount.ends_on},
                product_id=product.id,
                size=size.label,
                today=today,
            ):
                trade = discount.value
                break
        options.append(
            {
                "id": product.id,
                "brand_code": brand.code,
                "brand_name": brand.name,
                "size": size.label,
                "pattern": product.pattern,
                "invoice": float(product.invoice_price) if product.invoice_price is not None else None,
                "trade_percent": float(trade),
                "gst_rate": float(category.rate),
                "hsn": category.hsn,
            }
        )
    return options
