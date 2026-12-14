from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models.crm import CrmSettings, Enquiry, PipelineAccount


def test_crm_settings_has_one_row_with_target_20() -> None:
    db = SessionLocal()
    try:
        rows = db.query(CrmSettings).all()
        assert len(rows) == 1
        assert rows[0].singleton_key is True
        assert rows[0].weekly_call_target == 20
    finally:
        db.close()


def test_second_crm_settings_row_is_rejected() -> None:
    db = SessionLocal()
    try:
        db.add(CrmSettings(singleton_key=True, weekly_call_target=20))
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def test_enquiry_can_be_inserted_and_deleted() -> None:
    db = SessionLocal()
    enquiry_id: int | None = None
    try:
        enquiry = Enquiry(
            enquiry_date=date(2026, 12, 1),
            customer_name="Schema check",
            mobile="9847012345",
            source="phone_call",
        )
        db.add(enquiry)
        db.commit()
        enquiry_id = enquiry.id
        assert enquiry.status == "open"
        assert enquiry.lost_reason is None
        db.delete(enquiry)
        db.commit()
        deleted_id = enquiry_id
        enquiry_id = None
        assert db.get(Enquiry, deleted_id) is None
    finally:
        if enquiry_id is not None:
            leftover = db.get(Enquiry, enquiry_id)
            if leftover is not None:
                db.delete(leftover)
                db.commit()
        db.close()


def test_lost_enquiry_without_a_reason_is_rejected() -> None:
    db = SessionLocal()
    try:
        db.add(
            Enquiry(
                enquiry_date=date(2026, 12, 1),
                customer_name="Closed without a reason",
                mobile="9847012346",
                source="instagram",
                status="lost",
                lost_reason=None,
                next_follow_up=None,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def test_lost_pipeline_account_cannot_keep_a_follow_up() -> None:
    db = SessionLocal()
    try:
        db.add(
            PipelineAccount(
                business_name="Schema fleet",
                business_type="fleet",
                current_supplier="Not known",
                stage="lost",
                next_follow_up=date(2026, 12, 1) + timedelta(days=7),
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()
