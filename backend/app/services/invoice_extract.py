"""Read a supplier invoice with a configured extractor. Missing tools do not invent values."""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.core.config import settings

_GSTIN = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
_DATE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b|\b(\d{4})-(\d{2})-(\d{2})\b")
_SIZE = re.compile(r"\b(\d{3}/\d{2}\s*R\s*\d{2}|\d{3}/\d{2}R\d{2})\b", re.I)
_HSN = re.compile(r"\b(40\d{2}(?:\s?\d{2}){0,2})\b")
_MONEY = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)(?![\d.])")


def extractor_name() -> str:
    return (settings.invoice_extractor or "auto").strip().lower() or "auto"


def extract_invoice(content: bytes, content_type: str) -> dict:
    """Return extracted fields. status is extracted, low, unavailable, or failed."""
    chosen = extractor_name()
    if chosen == "none":
        return _empty("unavailable", "Invoice reading is turned off. Enter the invoice by hand.")
    text, method, problem = _read_text(content, content_type, chosen)
    if problem:
        return _empty("unavailable" if method == "none" else "failed", problem)
    if not text.strip():
        return _empty("failed", "No text could be read from this file. Enter the invoice by hand.")
    parsed = parse_invoice_text(text)
    parsed["method"] = method
    parsed["status"] = "low" if parsed["low_confidence"] else "extracted"
    parsed["message"] = (
        "Some fields were unclear. Check every line before posting."
        if parsed["low_confidence"]
        else "Check the extracted invoice before posting."
    )
    return parsed


def parse_invoice_text(text: str) -> dict:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    blob = "\n".join(lines)
    gstins = _GSTIN.findall(blob.upper())
    supplier_gstin = gstins[0] if gstins else ""
    invoice_number = _labelled(blob, ("invoice no", "invoice number", "inv no", "bill no"))
    invoice_date = _labelled_date(blob, ("invoice date", "bill date", "dated"))
    due_date = _labelled_date(blob, ("due date", "due on"))
    po_ref = _labelled(blob, ("purchase order", "po no", "po number", "order no"))
    supplier_name = _labelled(blob, ("supplier", "sold by", "from"))
    items = []
    low = []
    for line in lines:
        size = _SIZE.search(line)
        if not size:
            continue
        amounts = [_decimal(token) for token in _MONEY.findall(line.replace(size.group(1), " "))]
        amounts = [value for value in amounts if value is not None]
        quantity = None
        rate = None
        if amounts:
            whole = [value for value in amounts if value == value.to_integral_value() and value <= 500]
            quantity = int(whole[0]) if whole else None
            priced = [value for value in amounts if value >= 100]
            rate = priced[-1] if priced else None
        hsn_match = _HSN.search(line)
        item = {
            "description": line[:200],
            "size": _normal_size(size.group(1)),
            "pattern": "",
            "brand": _brand_in(line),
            "hsn": hsn_match.group(1).replace(" ", "") if hsn_match else "",
            "quantity": quantity,
            "rate": float(rate) if rate is not None else None,
            "discount_percent": None,
            "gst_rate": None,
            "confidence": "high" if quantity and rate else "low",
        }
        if item["confidence"] == "low":
            low.append(line[:80])
        items.append(item)
    taxable = _labelled_amount(blob, ("taxable value", "taxable amount", "taxable"))
    gst_amount = _labelled_amount(blob, ("gst amount", "total tax", "igst", "cgst"))
    total = _labelled_amount(blob, ("invoice total", "grand total", "total amount", "amount payable"))
    paid = _labelled_amount(blob, ("amount paid", "paid amount"))
    outstanding = _labelled_amount(blob, ("outstanding", "balance due", "amount due"))
    if not supplier_gstin:
        low.append("supplier GSTIN")
    if not invoice_number:
        low.append("invoice number")
    if not invoice_date:
        low.append("invoice date")
    if not items:
        low.append("invoice lines")
    return {
        "supplier_name": supplier_name,
        "supplier_gstin": supplier_gstin,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "due_date": due_date,
        "purchase_order": po_ref,
        "taxable_amount": taxable,
        "gst_amount": gst_amount,
        "invoice_total": total,
        "amount_paid": paid,
        "outstanding": outstanding,
        "cgst": _labelled_amount(blob, ("cgst",)),
        "sgst": _labelled_amount(blob, ("sgst",)),
        "igst": _labelled_amount(blob, ("igst",)),
        "lines": items,
        "low_confidence": low,
    }


def _read_text(content: bytes, content_type: str, chosen: str) -> tuple[str, str, str | None]:
    if content_type == "application/pdf":
        text = _pdf_text(content)
        if text.strip():
            if chosen in {"auto", "pdf_text", "tesseract"}:
                return text, "pdf_text", None
        if chosen == "pdf_text":
            return "", "pdf_text", "This PDF has no text layer. Enter the invoice by hand, or enable OCR."
        if chosen in {"auto", "tesseract"}:
            return _ocr_pdf(content)
        return "", "none", "Invoice reading is not configured for this file."
    if chosen == "pdf_text":
        return "", "pdf_text", "Photo invoices need OCR. Enter the invoice by hand."
    if chosen in {"auto", "tesseract"}:
        return _ocr_image(content)
    return "", "none", "Invoice reading is not configured for this file."


def _pdf_text(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ""
    try:
        reader = PdfReader(io.BytesIO(content))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:
        return ""


def _ocr_image(content: bytes) -> tuple[str, str, str | None]:
    if shutil.which("tesseract") is None:
        return "", "none", "OCR is not installed. Enter the invoice by hand."
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        return "", "none", "OCR libraries are not installed. Enter the invoice by hand."
    try:
        image = Image.open(io.BytesIO(content))
        text = pytesseract.image_to_string(image)
    except Exception:
        return "", "tesseract", "The photo could not be read. Enter the invoice by hand."
    return text, "tesseract", None


def _ocr_pdf(content: bytes) -> tuple[str, str, str | None]:
    if shutil.which("pdftoppm") is None or shutil.which("tesseract") is None:
        return "", "none", "This PDF has no text layer and OCR is not available. Enter the invoice by hand."
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "invoice.pdf"
        source.write_bytes(content)
        prefix = Path(folder) / "page"
        try:
            rendered = subprocess.run(
                ["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", "2", str(source), str(prefix)],
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired):
            return "", "tesseract", "The PDF could not be rendered for OCR. Enter the invoice by hand."
        pages = sorted(Path(folder).glob("page*.png"))
        if rendered.returncode != 0 or not pages:
            return "", "tesseract", "The PDF could not be rendered for OCR. Enter the invoice by hand."
        texts = []
        for page in pages:
            text, _method, problem = _ocr_image(page.read_bytes())
            if problem:
                return "", "tesseract", problem
            texts.append(text)
        return "\n".join(texts), "tesseract", None


def _empty(status: str, message: str) -> dict:
    return {
        "status": status,
        "method": "none",
        "message": message,
        "supplier_name": "",
        "supplier_gstin": "",
        "invoice_number": "",
        "invoice_date": "",
        "due_date": "",
        "purchase_order": "",
        "taxable_amount": None,
        "gst_amount": None,
        "invoice_total": None,
        "amount_paid": None,
        "outstanding": None,
        "cgst": None,
        "sgst": None,
        "igst": None,
        "lines": [],
        "low_confidence": ["manual entry"],
    }


def _labelled(blob: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        match = re.search(label + r"\s*[:#-]?\s*([A-Z0-9][A-Z0-9/._-]{1,40})", blob, re.I)
        if match:
            return match.group(1).strip()
    return ""


def _labelled_date(blob: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        match = re.search(label + r"\s*[:#-]?\s*([0-9]{1,4}[/-][0-9]{1,2}[/-][0-9]{2,4})", blob, re.I)
        if match:
            parsed = _parse_date(match.group(1))
            if parsed:
                return parsed
    found = _DATE.search(blob)
    if not found:
        return ""
    return _parse_date(found.group(0)) or ""


def _parse_date(raw: str) -> str | None:
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _labelled_amount(blob: str, labels: tuple[str, ...]) -> float | None:
    for label in labels:
        match = re.search(label + r"[^\d]{0,12}(\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)", blob, re.I)
        if match:
            value = _decimal(match.group(1))
            if value is not None:
                return float(value)
    return None


def _decimal(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


def _normal_size(raw: str) -> str:
    compact = re.sub(r"\s+", "", raw.upper())
    match = re.match(r"(\d{3}/\d{2})R(\d{2})", compact)
    if not match:
        return raw
    return f"{match.group(1)} R{match.group(2)}"


def _brand_in(line: str) -> str:
    upper = line.upper()
    for name in ("MRF", "APOLLO", "CEAT", "BRIDGESTONE", "YOKOHAMA", "GOODYEAR", "JK TYRE", "CONTINENTAL"):
        if name in upper:
            return name.title() if name != "MRF" else "MRF"
    return ""
