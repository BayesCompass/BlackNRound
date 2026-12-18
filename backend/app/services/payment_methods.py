"""Customer payment methods shared by billing and customer orders.

Existing inward and order records store bank payments as "Bank transfer".
"Bank Transfer" is accepted and stored with that same spelling.
"""

PAYMENT_METHODS = ("Cash", "UPI", "Card", "Bank transfer", "Cheque")
PAYMENT_METHOD_HINT = "Choose Cash, UPI, Card, Bank transfer, or Cheque."


def normalize_payment_method(value: str | None) -> str:
    mode = (value or "").strip()
    if mode == "Bank Transfer":
        return "Bank transfer"
    return mode
