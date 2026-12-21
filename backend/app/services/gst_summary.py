"""GST period summary from posted sales bills and purchase invoices.

Figures use the tax, rate, and HSN stored on each document. A later GST-rate
change does not rewrite an earlier bill.
"""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import User
from app.models.billing import SalesBill, SalesBillLine, SalesBillService
from app.models.inventory import PurchaseInvoice, SupplierCreditNote
from app.models.products import GstCategory
from app.models.settings import BusinessProfile, Supplier
from app.schemas.accounts import GstSave
from app.services.dashboard_read import _add_months, _day_label, _next_day
from app.services.inventory import is_interstate, money
from app.schemas.settings import GstUpdate
from app.services.settings_admin import state_of, update_gst
from app.utils.dates import workshop_today

_EMAIL = re.compile(r".+@.+\..+")
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _amount(value: Decimal) -> str:
    return f"{money(value):.2f}"


def _profile(db: Session, workshop_id: int) -> BusinessProfile | None:
    return db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one_or_none()


def _filing(profile: BusinessProfile | None) -> str:
    if profile is not None and profile.gst_filing in {"Monthly", "Quarterly"}:
        return profile.gst_filing
    return "Monthly"


def _month_end(year: int, month: int) -> date:
    return date(year, month, monthrange(year, month)[1])


def periods_for(today: date, filing: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    if filing == "Quarterly":
        start_month = today.month - ((today.month - 1) % 3)
        for step in range(6):
            year, month = _add_months(today.year, start_month, -3 * step)
            end_year, end_month = _add_months(year, month, 2)
            end = _month_end(end_year, end_month)
            start = date(year, month, 1)
            rows.append(
                {
                    "key": f"q{step}",
                    "name": f"{_MONTHS[month - 1]} – {_MONTHS[end_month - 1]} {end_year}",
                    "from": start,
                    "to": min(end, today),
                    "end": end,
                    "open": end > today,
                    "year": end_year,
                    "month_end": end_month,
                    "month_start": month,
                    "year_start": year,
                }
            )
        return rows
    for step in range(12):
        year, month = _add_months(today.year, today.month, -step)
        end = _month_end(year, month)
        rows.append(
            {
                "key": f"m{step}",
                "name": f"{_MONTHS[month - 1]} {year}",
                "from": date(year, month, 1),
                "to": min(end, today),
                "end": end,
                "open": end > today,
                "year": year,
                "month_end": month,
                "month_start": month,
                "year_start": year,
            }
        )
    return rows


def dues_for(period: dict[str, object], filing: str) -> list[dict[str, object]]:
    year = int(period["year"])
    month_end = int(period["month_end"])
    if filing == "Quarterly":
        rows: list[dict[str, object]] = []
        for offset in (0, 1):
            month_year, month = _add_months(int(period["year_start"]), int(period["month_start"]), offset)
            due_year, due_month = _add_months(month_year, month, 1)
            rows.append(
                {
                    "form": "Tax payment (PMT-06)",
                    "period": f"{_MONTHS[month - 1]} {month_year}",
                    "due": date(due_year, due_month, 25),
                    "due_day": 25,
                }
            )
        rows.append({"form": "GSTR-1", "period": str(period["name"]), "due": _next_day(year, month_end, 13), "due_day": 13})
        rows.append(
            {"form": "GSTR-3B and tax", "period": str(period["name"]), "due": _next_day(year, month_end, 22), "due_day": 22}
        )
        return rows
    return [
        {"form": "GSTR-1", "period": str(period["name"]), "due": _next_day(year, month_end, 11), "due_day": 11},
        {"form": "GSTR-3B and tax", "period": str(period["name"]), "due": _next_day(year, month_end, 20), "due_day": 20},
    ]


def _when(due: date, today: date) -> tuple[str, bool]:
    days = (due - today).days
    if days < 0:
        return f"{-days} days ago", True
    if days == 0:
        return "today", True
    return f"in {days} days", False


def _pick(periods: list[dict[str, object]], filing: str, requested: str | None, today: date) -> dict[str, object]:
    if requested:
        chosen = next((row for row in periods if row["key"] == requested), None)
        if chosen is None:
            raise AuthFailure(422, "Choose a filing period from the list.")
        return chosen
    if filing == "Quarterly":
        finished = next((row for row in periods if not row["open"]), None)
        if finished is not None:
            return finished
    upcoming = []
    for period in periods[:3]:
        for due in dues_for(period, filing):
            if due["form"] != "Tax payment (PMT-06)" and due["due"] >= today:
                upcoming.append((due["due"], period))
    if upcoming:
        upcoming.sort(key=lambda item: item[0])
        return upcoming[0][1]
    return periods[0]


def _split(gst: Decimal, interstate: bool) -> tuple[Decimal, Decimal, Decimal]:
    if interstate:
        return Decimal("0.00"), Decimal("0.00"), money(gst)
    half = money(gst / 2)
    return half, money(gst - half), Decimal("0.00")


def _descriptions(db: Session, workshop_id: int) -> dict[str, str]:
    found: dict[str, str] = {}
    for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id).all():
        found[row.hsn.replace(" ", "")] = row.name
    return found


def _document_lines(
    bill: SalesBill,
    lines: list[SalesBillLine],
    services: list[SalesBillService],
) -> list[dict[str, object]]:
    discount = bill.discount_percent or Decimal("0")
    factor = Decimal("1") - (discount / Decimal("100"))
    offer = money(bill.offer_amount or 0)
    tyre_total = money(bill.tyre_amount or 0)
    rows: list[dict[str, object]] = []
    for line in lines:
        share = (money(line.amount) / tyre_total) if tyre_total else Decimal("0")
        taxable = money((money(line.amount) - offer * share) * factor)
        rows.append(
            {
                "hsn": line.hsn,
                "rate": money(line.gst_rate),
                "quantity": Decimal(line.quantity),
                "unit": "NOS",
                "taxable": taxable,
            }
        )
    charged = [row for row in services if not row.free and money(row.amount) > 0]
    if charged:
        service_total = money(sum((money(row.amount) for row in charged), Decimal("0")))
        taxable = money(service_total * factor)
        quantity = Decimal(sum(row.quantity for row in charged))
        rows.append(
            {
                "hsn": charged[0].hsn,
                "rate": money(charged[0].gst_rate),
                "quantity": quantity,
                "unit": "OTH",
                "taxable": taxable,
            }
        )
    return rows


def _series_key(number: str) -> str:
    return re.sub(r"\d+$", "", number)


def _gstin(value: str | None) -> str:
    return (value or "").strip()


def _state_known(gstin: str) -> bool:
    code = gstin[:2]
    return len(code) == 2 and code.isdigit()


def _sum_period(
    db: Session,
    workshop_id: int,
    start: date,
    end: date,
    descriptions: dict[str, str],
    home_gstin: str,
    today: date,
) -> dict[str, object]:
    bills = (
        db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == workshop_id,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= end,
        )
        .order_by(SalesBill.bill_date, SalesBill.number)
        .all()
    )
    bill_ids = [bill.id for bill in bills]
    lines_by: dict[int, list[SalesBillLine]] = {bill_id: [] for bill_id in bill_ids}
    services_by: dict[int, list[SalesBillService]] = {bill_id: [] for bill_id in bill_ids}
    if bill_ids:
        for line in db.query(SalesBillLine).filter(SalesBillLine.bill_id.in_(bill_ids)).order_by(SalesBillLine.id).all():
            lines_by[line.bill_id].append(line)
        for service in (
            db.query(SalesBillService).filter(SalesBillService.bill_id.in_(bill_ids)).order_by(SalesBillService.id).all()
        ):
            services_by[service.bill_id].append(service)

    documents: list[dict[str, object]] = []
    for bill in bills:
        parts = _document_lines(bill, lines_by[bill.id], services_by[bill.id])
        gst = money(bill.gst_amount)
        cgst, sgst, igst = _split(gst, bill.interstate)
        rates = []
        for part in parts:
            label = f"{part['rate']:.2f}"
            if label not in rates:
                rates.append(label)
        documents.append(
            {
                "number": bill.number,
                "date": bill.bill_date.isoformat(),
                "date_label": _day_label(bill.bill_date),
                "kind": "Service bill" if bill.service_only else "Tyre bill",
                "name": bill.customer_name,
                "gstin": bill.customer_gstin,
                "taxable": money(bill.taxable_amount),
                "gst": gst,
                "cgst": cgst,
                "sgst": sgst,
                "igst": igst,
                "interstate": bill.interstate,
                "rates": rates,
                "parts": parts,
            }
        )

    b2b = [row for row in documents if row["gstin"]]
    b2c = [row for row in documents if not row["gstin"]]
    rate_map: dict[str, Decimal] = {}
    for document in b2c:
        for part in document["parts"]:
            key = f"{part['rate']:.2f}"
            rate_map[key] = rate_map.get(key, Decimal("0")) + part["taxable"]
    b2c_rows = []
    for rate in sorted(rate_map, key=lambda item: Decimal(item), reverse=True):
        taxable = money(rate_map[rate])
        gst = money(taxable * Decimal(rate) / Decimal("100"))
        half = money(gst / 2)
        b2c_rows.append(
            {
                "rate": rate,
                "taxable": _amount(taxable),
                "cgst": _amount(half),
                "sgst": _amount(money(gst - half)),
                "gst": _amount(gst),
            }
        )

    hsn_map: dict[tuple[str, str], dict[str, object]] = {}
    for document in documents:
        for part in document["parts"]:
            key = (str(part["hsn"]), f"{part['rate']:.2f}")
            row = hsn_map.setdefault(
                key,
                {
                    "hsn": part["hsn"],
                    "description": descriptions.get(str(part["hsn"]).replace(" ", ""), ""),
                    "unit": part["unit"],
                    "quantity": Decimal("0"),
                    "taxable": Decimal("0"),
                    "rate": key[1],
                },
            )
            row["quantity"] = row["quantity"] + part["quantity"]
            row["taxable"] = row["taxable"] + part["taxable"]
            if part["unit"] == "OTH":
                row["unit"] = "OTH"
    hsn_rows = []
    for row in sorted(hsn_map.values(), key=lambda item: item["taxable"], reverse=True):
        taxable = money(row["taxable"])
        gst = money(taxable * Decimal(str(row["rate"])) / Decimal("100"))
        hsn_rows.append(
            {
                "hsn": row["hsn"],
                "description": row["description"],
                "unit": row["unit"],
                "quantity": f"{row['quantity']:.0f}" if row["quantity"] == row["quantity"].to_integral_value() else f"{row['quantity']}",
                "taxable": _amount(taxable),
                "rate": row["rate"],
                "tax": _amount(gst),
            }
        )

    series_map: dict[str, dict[str, object]] = {}
    for document in documents:
        key = f"{_series_key(str(document['number']))}|{document['kind']}"
        row = series_map.get(key)
        if row is None:
            series_map[key] = {
                "series": _series_key(str(document["number"])),
                "kind": document["kind"],
                "first": document["number"],
                "last": document["number"],
                "count": 1,
                "cancelled": 0,
            }
            continue
        row["count"] = int(row["count"]) + 1
        if str(document["number"]) < str(row["first"]):
            row["first"] = document["number"]
        if str(document["number"]) > str(row["last"]):
            row["last"] = document["number"]

    invoices = (
        db.query(PurchaseInvoice)
        .filter(
            PurchaseInvoice.dealer_setup_id == workshop_id,
            PurchaseInvoice.invoice_date >= start,
            PurchaseInvoice.invoice_date <= end,
        )
        .all()
    )
    suppliers = {
        row.id: row
        for row in db.query(Supplier).filter(Supplier.dealer_setup_id == workshop_id).all()
    }
    itc_map: dict[tuple[int, bool, str], dict[str, object]] = {}
    eligible_gst = Decimal("0")
    eligible_taxable = Decimal("0")
    eligible_count = 0
    non_claimable_gst = Decimal("0")
    purchase_cgst = Decimal("0")
    purchase_sgst = Decimal("0")
    purchase_igst = Decimal("0")
    for invoice in invoices:
        supplier = suppliers.get(invoice.supplier_id)
        gstin = _gstin(invoice.supplier_gstin)
        claimable = bool(gstin)
        key = (invoice.supplier_id, claimable, gstin)
        row = itc_map.setdefault(
            key,
            {
                "supplier": supplier.name if supplier is not None else "Supplier",
                "gstin": gstin,
                "gstin_missing": not claimable,
                "claimable": claimable,
                "count": 0,
                "taxable": Decimal("0"),
                "gst": Decimal("0"),
            },
        )
        row["count"] = int(row["count"]) + 1
        row["taxable"] = row["taxable"] + money(invoice.taxable_amount)
        row["gst"] = row["gst"] + money(invoice.gst_amount)
        if claimable:
            eligible_count += 1
            eligible_taxable += money(invoice.taxable_amount)
            eligible_gst += money(invoice.gst_amount)
            purchase_cgst += money(invoice.cgst_amount)
            purchase_sgst += money(invoice.sgst_amount)
            purchase_igst += money(invoice.igst_amount)
        else:
            non_claimable_gst += money(invoice.gst_amount)
    itc_rows = []
    for row in sorted(itc_map.values(), key=lambda item: (not item["claimable"], -item["gst"])):
        itc_rows.append(
            {
                "supplier": row["supplier"],
                "gstin": row["gstin"],
                "gstin_missing": row["gstin_missing"],
                "claimable": row["claimable"],
                "count": row["count"],
                "taxable": _amount(row["taxable"]),
                "gst": _amount(row["gst"]),
            }
        )

    notes = (
        db.query(SupplierCreditNote)
        .filter(
            SupplierCreditNote.dealer_setup_id == workshop_id,
            SupplierCreditNote.note_date >= start,
            SupplierCreditNote.note_date <= end,
            SupplierCreditNote.note_date <= today,
            SupplierCreditNote.gst_amount > 0,
        )
        .order_by(SupplierCreditNote.id)
        .all()
    )
    linked_ids = [note.purchase_invoice_id for note in notes if note.purchase_invoice_id is not None]
    linked = {}
    if linked_ids:
        linked = {
            invoice.id: invoice
            for invoice in db.query(PurchaseInvoice)
            .filter(
                PurchaseInvoice.id.in_(linked_ids),
                PurchaseInvoice.dealer_setup_id == workshop_id,
            )
            .all()
        }
    warnings: list[str] = []
    credit_notes: list[dict[str, object]] = []
    reversal_gst = Decimal("0")
    reversal_taxable = Decimal("0")
    for note in notes:
        gst = money(note.gst_amount)
        taxable_note = money(note.taxable_amount)
        supplier = suppliers.get(note.supplier_id)
        supplier_name = supplier.name if supplier is not None else "Supplier"
        reversed_note = False
        detail = ""
        cgst = sgst = igst = Decimal("0")
        split_known = False
        if note.purchase_invoice_id is not None:
            invoice = linked.get(note.purchase_invoice_id)
            if invoice is None:
                detail = "Linked purchase invoice was not found in this workshop."
                warnings.append(f"Credit note {note.reference} is linked to an invoice that is not in this workshop.")
            elif not _gstin(invoice.supplier_gstin):
                detail = "Original purchase GSTIN is missing, so this credit note does not reverse claimable ITC."
            else:
                reversed_note = True
                cgst, sgst, igst = _split(gst, bool(invoice.interstate))
                split_known = True
                detail = "Reversed from claimable ITC"
        else:
            supplier_gstin = _gstin(supplier.gstin if supplier is not None else "")
            if not supplier_gstin:
                detail = "Supplier GSTIN is missing, so this on-account credit note does not reverse claimable ITC."
            else:
                reversed_note = True
                if _state_known(_gstin(home_gstin)) and _state_known(supplier_gstin):
                    cgst, sgst, igst = _split(gst, is_interstate(home_gstin, supplier_gstin))
                    split_known = True
                    detail = "Reversed from claimable ITC"
                else:
                    detail = "Reversed from claimable ITC. CGST, SGST, and IGST could not be split."
                    warnings.append(
                        f"Credit note {note.reference} could not be split into CGST, SGST, or IGST."
                    )
        if reversed_note:
            reversal_gst += gst
            reversal_taxable += taxable_note
            if split_known:
                purchase_cgst -= cgst
                purchase_sgst -= sgst
                purchase_igst -= igst
        credit_notes.append(
            {
                "id": note.id,
                "supplier": supplier_name,
                "reference": note.reference,
                "reason": note.reason,
                "note_date": note.note_date.isoformat(),
                "taxable": _amount(taxable_note),
                "gst": _amount(gst),
                "reversed": reversed_note,
                "detail": detail,
            }
        )

    collected = money(sum((row["gst"] for row in documents), Decimal("0")))
    collected_igst = money(sum((row["igst"] for row in documents), Decimal("0")))
    collected_cgst = money(sum((row["cgst"] for row in documents), Decimal("0")))
    collected_sgst = money(sum((row["sgst"] for row in documents), Decimal("0")))
    purchases = money(eligible_gst - reversal_gst)
    claimable_taxable = money(eligible_taxable - reversal_taxable)
    taxable = money(sum((row["taxable"] for row in documents), Decimal("0")))
    net = money(collected - purchases)
    b2b_taxable = money(sum((row["taxable"] for row in b2b), Decimal("0")))
    b2b_gst = money(sum((row["gst"] for row in b2b), Decimal("0")))
    b2c_taxable = money(sum((row["taxable"] for row in b2c), Decimal("0")))
    b2c_gst = money(sum((row["gst"] for row in b2c), Decimal("0")))
    return {
        "documents": documents,
        "b2b": b2b,
        "b2c_rows": b2c_rows,
        "b2c_count": len(b2c),
        "hsn": hsn_rows,
        "series": list(series_map.values()),
        "itc": itc_rows,
        "itc_count": eligible_count,
        "itc_taxable": claimable_taxable,
        "itc_breakdown": {
            "eligible_purchase_gst": money(eligible_gst),
            "non_claimable_gst": money(non_claimable_gst),
            "credit_note_reversals": money(reversal_gst),
            "net_claimable_itc": purchases,
        },
        "credit_notes": credit_notes,
        "itc_warnings": warnings,
        "taxable": taxable,
        "collected": collected,
        "collected_cgst": collected_cgst,
        "collected_sgst": collected_sgst,
        "collected_igst": collected_igst,
        "purchases": purchases,
        "purchase_cgst": money(purchase_cgst),
        "purchase_sgst": money(purchase_sgst),
        "purchase_igst": money(purchase_igst),
        "net": net,
        "b2b_taxable": b2b_taxable,
        "b2b_gst": b2b_gst,
        "b2c_taxable": b2c_taxable,
        "b2c_gst": b2c_gst,
    }


def _public_period(period: dict[str, object]) -> dict[str, object]:
    return {
        "key": period["key"],
        "name": period["name"],
        "open": period["open"],
        "from": period["from"].isoformat(),
        "to": period["to"].isoformat(),
    }


def read_gst(db: Session, actor: User, period_key: str | None) -> dict[str, object]:
    today = workshop_today()
    profile = _profile(db, actor.dealer_setup_id)
    filing = _filing(profile)
    periods = periods_for(today, filing)
    chosen = _pick(periods, filing, period_key, today)
    descriptions = _descriptions(db, actor.dealer_setup_id)
    home_gstin = profile.gstin if profile is not None else ""
    figures = _sum_period(
        db,
        actor.dealer_setup_id,
        chosen["from"],
        chosen["to"],
        descriptions,
        home_gstin,
        today,
    )
    dues = dues_for(chosen, filing)
    gstr1_due = next(row for row in dues if row["form"] == "GSTR-1")
    gstr3_due = next(row for row in dues if row["form"] == "GSTR-3B and tax")
    gstr1_when, gstr1_overdue = _when(gstr1_due["due"], today)
    gstr3_when, gstr3_overdue = _when(gstr3_due["due"], today)
    net = figures["net"]
    intra_out = money(figures["collected"] - figures["collected_igst"])
    intra_in = money(figures["purchase_cgst"] + figures["purchase_sgst"])
    tile_cgst = money((intra_out - intra_in) / 2)
    tile_sgst = money(intra_out - intra_in - tile_cgst)
    tile_igst = money(figures["collected_igst"] - figures["purchase_igst"])
    pmt_rows: list[dict[str, object]] = []
    pmt_paid = Decimal("0")
    if filing == "Quarterly":
        for due in dues:
            if due["form"] != "Tax payment (PMT-06)":
                continue
            month_name = str(due["period"])
            month_number = _MONTHS.index(month_name.split(" ")[0]) + 1
            year = int(month_name.split(" ")[1])
            start = date(year, month_number, 1)
            if start > today:
                pmt_rows.append(
                    {
                        "period": month_name,
                        "due_label": _day_label(due["due"]),
                        "when": _when(due["due"], today)[0],
                        "overdue": False,
                        "amount": None,
                    }
                )
                continue
            month_figures = _sum_period(
                db,
                actor.dealer_setup_id,
                start,
                min(_month_end(year, month_number), today),
                descriptions,
                home_gstin,
                today,
            )
            amount = max(Decimal("0"), month_figures["net"])
            pmt_paid += amount
            when, overdue = _when(due["due"], today)
            pmt_rows.append(
                {
                    "period": month_name,
                    "due_label": _day_label(due["due"]),
                    "when": when,
                    "overdue": overdue,
                    "amount": _amount(amount),
                }
            )
    b2b_rows = []
    for row in figures["b2b"]:
        b2b_rows.append(
            {
                "number": row["number"],
                "date_label": row["date_label"],
                "buyer": row["name"],
                "gstin": row["gstin"],
                "taxable": _amount(row["taxable"]),
                "gst": _amount(row["gst"]),
                "rates": ", ".join(f"{Decimal(rate):g}%" for rate in row["rates"]),
                "cgst": _amount(row["cgst"]),
                "sgst": _amount(row["sgst"]),
                "igst": _amount(row["igst"]),
            }
        )
    payable_cgst = money(figures["collected_cgst"] - figures["purchase_cgst"])
    payable_sgst = money(figures["collected_sgst"] - figures["purchase_sgst"])
    payable_igst = money(figures["collected_igst"] - figures["purchase_igst"])
    gstin = profile.gstin if profile is not None else ""
    return {
        "filing": filing,
        "ca_name": profile.ca_name if profile is not None else "",
        "ca_email": profile.ca_email if profile is not None else "",
        "home_state": state_of(gstin),
        "periods": [_public_period(row) for row in periods],
        "period": _public_period(chosen),
        "gstr1": {
            "due_label": _day_label(gstr1_due["due"]),
            "due_day": gstr1_due["due_day"],
            "when": gstr1_when,
            "overdue": gstr1_overdue,
            "b2b_count": len(figures["b2b"]),
            "b2b_taxable": _amount(figures["b2b_taxable"]),
            "b2b_gst": _amount(figures["b2b_gst"]),
            "b2c_count": figures["b2c_count"],
            "b2c_taxable": _amount(figures["b2c_taxable"]),
            "b2c_gst": _amount(figures["b2c_gst"]),
            "hsn_count": len(figures["hsn"]),
            "bills_used": len(figures["documents"]),
            "cancelled": 0,
            "taxable": _amount(figures["taxable"]),
            "gst": _amount(figures["collected"]),
        },
        "gstr3b": {
            "due_label": _day_label(gstr3_due["due"]),
            "due_day": gstr3_due["due_day"],
            "when": gstr3_when,
            "overdue": gstr3_overdue,
            "collected": _amount(figures["collected"]),
            "purchases": _amount(figures["purchases"]),
            "net": _amount(net),
            "credit": net < 0,
            "cgst": _amount(tile_cgst),
            "sgst": _amount(tile_sgst),
            "igst": _amount(tile_igst),
            "pmt_paid": _amount(pmt_paid) if filing == "Quarterly" else None,
            "balance": _amount(max(Decimal("0"), net - pmt_paid)) if filing == "Quarterly" else None,
        },
        "pmt06": pmt_rows,
        "b2b": b2b_rows,
        "b2b_count": len(b2b_rows),
        "b2b_taxable": _amount(figures["b2b_taxable"]),
        "b2b_gst": _amount(figures["b2b_gst"]),
        "b2c": figures["b2c_rows"],
        "b2c_count": figures["b2c_count"],
        "series": figures["series"],
        "hsn": figures["hsn"],
        "itc": figures["itc"],
        "itc_totals": {
            "count": figures["itc_count"],
            "taxable": _amount(figures["itc_taxable"]),
            "gst": _amount(figures["purchases"]),
        },
        "itc_breakdown": {
            "eligible_purchase_gst": _amount(figures["itc_breakdown"]["eligible_purchase_gst"]),
            "non_claimable_gst": _amount(figures["itc_breakdown"]["non_claimable_gst"]),
            "credit_note_reversals": _amount(figures["itc_breakdown"]["credit_note_reversals"]),
            "net_claimable_itc": _amount(figures["itc_breakdown"]["net_claimable_itc"]),
            "warnings": figures["itc_warnings"],
        },
        "credit_notes": figures["credit_notes"],
        "net": {
            "collected_cgst": _amount(figures["collected_cgst"]),
            "collected_sgst": _amount(figures["collected_sgst"]),
            "collected_igst": _amount(figures["collected_igst"]),
            "collected": _amount(figures["collected"]),
            "purchase_cgst": _amount(figures["purchase_cgst"]),
            "purchase_sgst": _amount(figures["purchase_sgst"]),
            "purchase_igst": _amount(figures["purchase_igst"]),
            "purchases": _amount(figures["purchases"]),
            "payable_cgst": _amount(payable_cgst),
            "payable_sgst": _amount(payable_sgst),
            "payable_igst": _amount(payable_igst),
            "payable": _amount(net),
        },
    }


def save_gst(db: Session, actor: User, payload: GstSave) -> dict[str, object]:
    if payload.ca_email and _EMAIL.fullmatch(payload.ca_email) is None:
        raise AuthFailure(422, "That email doesn’t look right.")
    update_gst(
        db,
        actor,
        GstUpdate(gst_filing=payload.gst_filing, ca_name=payload.ca_name, ca_email=payload.ca_email),
    )
    return read_gst(db, actor, None)
