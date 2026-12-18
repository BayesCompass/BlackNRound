"""Dashboard reads real stock, supplier dues, and schemes. It does not invent sales."""

from fastapi.testclient import TestClient

from app.main import app
from tests.owner_session import ensure_owner_session


def test_dashboard_requires_the_dashboard_module() -> None:
    from sqlalchemy import text

    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        for table in (
            "sales_order_emails",
            "sales_order_events",
            "sales_order_payments",
            "sales_order_lines",
            "sales_orders",
            "complaint_events",
            "complaints",
            "customer_payments",
            "sales_bill_services",
            "sales_bill_lines",
            "sales_bills",
        ):
            db.execute(text(f"DELETE FROM {table}"))
        db.commit()
    finally:
        db.close()
    with TestClient(app) as client:
        denied = client.get("/api/v1/dashboard")
        assert denied.status_code == 401
        ensure_owner_session(client)
        opened = client.get("/api/v1/dashboard")
        assert opened.status_code == 200
        body = opened.json()
        assert body["see_cost"] is True
        labels = [card["label"] for card in body["kpis"]]
        assert labels == [
            "Sales this month",
            "Sales this FY",
            "Received this month",
            "Due to us",
            "Due by us",
            "Service revenue",
            "Stock value",
            "Customers this month",
            "Vehicles serviced",
            "Open complaints",
        ]
        sales = next(card for card in body["kpis"] if card["label"] == "Sales this month")
        assert sales["available"] is False
        assert sales["value"] is None
        stock = next(card for card in body["kpis"] if card["label"] == "Stock value")
        assert stock["available"] is True
        due = next(card for card in body["kpis"] if card["label"] == "Due by us")
        assert due["available"] is True
        assert body["setup"] is None or body["setup"]["total"] == 4
        assert "schemes" in body
        assert body["gst"] is None or body["gst"]["items"]
        client.cookies.clear()
        denied_again = client.get("/api/v1/dashboard")
        assert denied_again.status_code == 401


def test_me_includes_workshop_identity_without_business_settings() -> None:
    with TestClient(app) as client:
        ensure_owner_session(client)
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        body = me.json()
        assert "trade_name" in body
        assert "short_code" in body
        assert "logo" in body
        assert "gstin" not in body
        assert "address" not in body
