import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal, engine
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.crm import Enquiry
from app.models.setup import DealerSetup, RecurringExpense

_BACKEND = Path(__file__).resolve().parents[1]
_PRESERVED = ("dealer_setups", "onboarding_steps", "recurring_expenses", "crm_settings", "enquiries", "enquiry_calls", "pipeline_accounts", "pipeline_calls")


def _counts() -> dict[str, int]:
    db = SessionLocal()
    try:
        return {table: int(db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()) for table in _PRESERVED}
    finally:
        db.close()


def _dealer_id() -> int:
    db = SessionLocal()
    try:
        return int(db.execute(text("SELECT id FROM dealer_setups")).scalar_one())
    finally:
        db.close()


def _user(dealer_id: int, mobile: str, role: str = "owner", *, active: bool = True) -> User:
    return User(
        dealer_setup_id=dealer_id,
        name="Access schema",
        mobile=mobile,
        role=role,
        password_hash="not-a-real-hash",
        is_active=active,
        all_locations=True,
    )


def test_shop_location_is_seeded_for_the_existing_workshop() -> None:
    db = SessionLocal()
    try:
        shops = db.query(Location).filter(Location.code == "SHOP").all()
        assert len(shops) == 1
        shop = shops[0]
        assert shop.name == "Shop"
        assert shop.location_type == "store"
        assert shop.is_main is True
        assert shop.is_active is True
        assert shop.dealer_setup_id == db.query(DealerSetup).one().id
    finally:
        db.close()


def test_second_main_location_and_duplicate_code_are_rejected() -> None:
    db = SessionLocal()
    try:
        dealer_id = db.query(DealerSetup).one().id
        db.add(Location(dealer_setup_id=dealer_id, code="YARD", name="Yard", location_type="godown", is_main=True))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(Location(dealer_setup_id=dealer_id, code="SHOP", name="Another shop", location_type="store", is_main=False))
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def _detach(db, user_id: int) -> None:
    db.query(UserLocation).filter(UserLocation.user_id == user_id).delete()
    db.query(UserSession).filter(UserSession.user_id == user_id).delete()
    db.query(ActivityLog).filter((ActivityLog.actor_user_id == user_id) | (ActivityLog.subject_user_id == user_id)).delete()


def _park(db, mobile: str) -> None:
    """Move a reused test mobile off the unique key without removing the last owner."""
    row = db.query(User).filter(User.mobile == mobile).one_or_none()
    if row is None:
        return
    owners = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).count()
    if row.role == "owner" and row.is_active and owners <= 1:
        row.email = None
        holder = db.query(User).filter(User.mobile == "9000000000").one_or_none()
        if holder is not None and holder.id != row.id:
            _detach(db, holder.id)
            db.delete(holder)
            db.flush()
        row.mobile = "9000000000"
        db.commit()
        return
    _detach(db, row.id)
    db.delete(row)
    db.commit()


def _sole_owner(db, dealer_id: int, mobile: str) -> User:
    _park(db, mobile)
    owner = _user(dealer_id, mobile)
    db.add(owner)
    db.commit()
    db.refresh(owner)
    others = db.query(User).filter(User.role == "owner", User.is_active.is_(True), User.id != owner.id).all()
    for other in others:
        other.is_active = False
        db.commit()
    return owner


def test_user_mobile_role_and_email_rules() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    try:
        _park(db, "9847000001")
        _park(db, "9847000002")
        _park(db, "9847000003")
        db.add(_user(dealer_id, "12345"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(_user(dealer_id, "9847000001", role="cashier"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        blank = _user(dealer_id, "9847000001")
        blank.password_hash = ""
        db.add(blank)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        missing_workshop = _user(999999, "9847000001")
        db.add(missing_workshop)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        first = _user(dealer_id, "9847000001")
        first.email = "owner@example.com"
        db.add(first)
        db.commit()
        db.refresh(first)
        assert first.must_change_password is False
        assert first.all_locations is True
        assert first.is_active is True
        assert first.password_set_at is not None
        assert first.deactivated_at is None
        db.add(_user(dealer_id, "9847000002", role="manager"))
        duplicate = _user(dealer_id, "9847000003", role="manager")
        duplicate.email = "owner@example.com"
        db.add(duplicate)
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def test_location_assignment_requires_real_user_and_location() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    _park(db, "9847000020")
    existing_yard = db.query(Location).filter(Location.code == "YARD20").one_or_none()
    if existing_yard is not None:
        db.query(UserLocation).filter(UserLocation.location_id == existing_yard.id).delete()
        db.delete(existing_yard)
        db.commit()
    owner = _user(dealer_id, "9847000020")
    try:
        db.add(owner)
        db.commit()
        yard = Location(dealer_setup_id=dealer_id, code="YARD20", name="Yard", location_type="godown", is_main=False)
        db.add(yard)
        db.commit()
        db.add(UserLocation(user_id=owner.id, location_id=yard.id))
        db.commit()
        assert db.query(UserLocation).filter(UserLocation.user_id == owner.id).count() == 1
        db.add(UserLocation(user_id=owner.id, location_id=yard.id))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(UserLocation(user_id=owner.id, location_id=999999))
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()
        db = SessionLocal()
        try:
            leftover_yard = db.query(Location).filter(Location.code == "YARD20").one_or_none()
            if leftover_yard is not None:
                db.query(UserLocation).filter(UserLocation.location_id == leftover_yard.id).delete()
                db.delete(leftover_yard)
            leftover_owner = db.query(User).filter(User.mobile == "9847000020").one_or_none()
            if leftover_owner is not None:
                db.query(UserLocation).filter(UserLocation.user_id == leftover_owner.id).delete()
                db.query(UserSession).filter(UserSession.user_id == leftover_owner.id).delete()
                db.query(ActivityLog).filter(
                    (ActivityLog.actor_user_id == leftover_owner.id)
                    | (ActivityLog.subject_user_id == leftover_owner.id)
                ).delete()
                db.delete(leftover_owner)
            db.commit()
        finally:
            db.close()


def test_session_token_is_unique_and_activity_action_is_checked() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    _park(db, "9847000030")
    db.query(UserSession).filter(UserSession.token_hash == "a" * 64).delete()
    db.commit()
    owner = _user(dealer_id, "9847000030")
    try:
        db.add(owner)
        db.commit()
        expires = datetime.now(UTC) + timedelta(hours=12)
        db.add(UserSession(user_id=owner.id, token_hash="a" * 64, expires_at=expires))
        db.commit()
        db.add(UserSession(user_id=owner.id, token_hash="a" * 64, expires_at=expires))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(ActivityLog(dealer_setup_id=dealer_id, actor_user_id=owner.id, action="not-a-real-action"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(
            ActivityLog(
                dealer_setup_id=dealer_id,
                actor_user_id=owner.id,
                action="user.created",
                subject_user_id=owner.id,
                detail="created",
            )
        )
        db.commit()
    finally:
        db.rollback()
        db.close()


def test_discount_limits_reject_a_second_row_and_bad_caps() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    try:
        db.query(DiscountLimits).delete()
        db.commit()
        db.add(DiscountLimits(dealer_setup_id=dealer_id))
        db.commit()
        stored = db.query(DiscountLimits).one()
        assert stored.owner_percent == Decimal("15.00")
        assert stored.manager_percent == Decimal("10.00")
        assert stored.counter_percent == Decimal("5.00")
        assert stored.accounts_percent == Decimal("0.00")
        db.add(DiscountLimits(dealer_setup_id=dealer_id))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        stored.accounts_percent = 1
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        stored = db.query(DiscountLimits).one()
        stored.manager_percent = 20
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        stored = db.query(DiscountLimits).one()
        stored.counter_percent = -1
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def test_last_owner_cannot_be_demoted_deactivated_or_deleted() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    try:
        owner = _sole_owner(db, dealer_id, "9847000040")
        owner_id = owner.id
        owner.role = "manager"
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        owner = db.get(User, owner_id)
        assert owner is not None
        owner.is_active = False
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        owner = db.get(User, owner_id)
        assert owner is not None and owner.is_active is True
        db.delete(owner)
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()


def test_simultaneous_owner_changes_cannot_remove_the_last_owner() -> None:
    db = SessionLocal()
    dealer_id = _dealer_id()
    try:
        extras = db.query(User).filter(User.role == "owner", User.is_active.is_(False)).all()
        for extra in extras:
            _detach(db, extra.id)
            db.delete(extra)
        db.commit()
        active = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).all()
        while len(active) > 2:
            active[-1].is_active = False
            db.commit()
            active = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).all()
        taken = {row.mobile for row in db.query(User).all()}
        serial = 100
        while len(active) < 2:
            mobile = f"9{serial:09d}"
            serial += 1
            if mobile in taken:
                continue
            db.add(_user(dealer_id, mobile))
            db.commit()
            taken.add(mobile)
            active = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).all()
        targets = [row.id for row in active[:2]]
    finally:
        db.close()

    results: list[str] = []
    barrier = threading.Barrier(2)

    def change(user_id: int, statement: str) -> None:
        connection = engine.connect()
        transaction = connection.begin()
        try:
            barrier.wait(timeout=5)
            connection.execute(text(statement), {"id": user_id})
            transaction.commit()
            results.append("ok")
        except Exception as exc:
            transaction.rollback()
            results.append(type(exc).__name__)
        finally:
            connection.close()

    first = threading.Thread(target=change, args=(targets[0], "UPDATE users SET is_active = false WHERE id = :id"))
    second = threading.Thread(target=change, args=(targets[1], "UPDATE users SET role = 'manager' WHERE id = :id"))
    first.start()
    second.start()
    first.join()
    second.join()
    assert results.count("ok") == 1
    assert any(name != "ok" for name in results)
    db = SessionLocal()
    try:
        assert db.query(User).filter(User.role == "owner", User.is_active.is_(True)).count() == 1
        enquiry_count = db.query(Enquiry).count()
        expense_count = db.query(RecurringExpense).count()
        assert enquiry_count >= 0
        assert expense_count >= 1
    finally:
        db.close()


def test_dealer_setup_row_lock_blocks_a_second_transaction() -> None:
    first = engine.connect()
    first_txn = first.begin()
    first.execute(text("SELECT id FROM dealer_setups WHERE singleton_key IS TRUE FOR UPDATE"))
    started = threading.Event()
    acquired = threading.Event()

    def waiter() -> None:
        second = engine.connect()
        second_txn = second.begin()
        try:
            started.set()
            second.execute(text("SELECT id FROM dealer_setups WHERE singleton_key IS TRUE FOR UPDATE"))
            acquired.set()
        finally:
            second_txn.rollback()
            second.close()

    thread = threading.Thread(target=waiter)
    thread.start()
    assert started.wait(2)
    assert acquired.wait(0.4) is False
    first_txn.rollback()
    first.close()
    assert acquired.wait(5)
    thread.join()


def test_migration_downgrade_and_upgrade_preserve_existing_rows() -> None:
    before = _counts()
    engine.dispose()
    try:
        downgrade = subprocess.run(
            [sys.executable, "-m", "alembic", "downgrade", "5b47c01cdf29"],
            cwd=_BACKEND,
            check=False,
            capture_output=True,
            text=True,
        )
        assert downgrade.returncode == 0, downgrade.stderr
        with engine.connect() as connection:
            present = connection.execute(
                text("SELECT to_regclass('public.users') IS NULL AND to_regclass('public.locations') IS NULL")
            ).scalar_one()
            assert present is True
            for table, count in before.items():
                assert connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == count
        upgrade = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=_BACKEND,
            check=False,
            capture_output=True,
            text=True,
        )
        assert upgrade.returncode == 0, upgrade.stderr
        with engine.connect() as connection:
            assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "d2f6a81c4e90"
            assert connection.execute(
                text(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_name = 'complaints' AND column_name IN ('sales_bill_id', 'sales_bill_line_id')"
                )
            ).scalar_one() == 2
            assert connection.execute(text("SELECT count(*) FROM locations WHERE code = 'SHOP' AND is_main IS TRUE")).scalar_one() == 1
            assert connection.execute(text("SELECT count(*) FROM users")).scalar_one() == 0
            for table, count in before.items():
                assert connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == count
            connection.rollback()
            refused = connection.begin()
            with pytest.raises(IntegrityError):
                connection.execute(
                    text(
                        """
                        INSERT INTO users (dealer_setup_id, name, mobile, role, password_hash)
                        SELECT id, 'Counter', '9847000099', 'counter', 'x' FROM dealer_setups
                        """
                    )
                )
                refused.commit()
            refused.rollback()
    finally:
        engine.dispose()
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=_BACKEND,
            check=False,
            capture_output=True,
            text=True,
        )
        engine.dispose()
