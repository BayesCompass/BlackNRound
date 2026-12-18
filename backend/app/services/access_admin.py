"""Owner administration of staff, locations, discount caps, and the activity list.

CRM, setup, and simulation rows are not given a location here. Those tables have
no location id. Location names, addresses, and running costs are recorded with
the settings action codes. Tyre counts are unsold quantities on the shared stock lots.
"""

import secrets
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.passwords import hash_password
from app.auth.permissions import DEFAULT_DISCOUNTS
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.schemas.access_admin import (
    DiscountUpdate,
    LocationCreate,
    LocationUpdate,
    StaffCreate,
    StaffUpdate,
)
from app.services.auth import _record, _workshop_id

_LAST_OWNER = "The workshop must keep one active owner."
_CENTS = Decimal("0.01")


def _lock(db: Session) -> int:
    return _workshop_id(db, lock=True)


def _cents(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_CENTS)


def _staff_payload(db: Session, user: User) -> dict[str, object]:
    location_ids = [
        row[0]
        for row in db.query(UserLocation.location_id)
        .filter(UserLocation.user_id == user.id)
        .order_by(UserLocation.location_id)
        .all()
    ]
    return {
        "id": user.id,
        "name": user.name,
        "mobile": user.mobile,
        "email": user.email,
        "role": user.role,
        "all_locations": user.all_locations,
        "location_ids": location_ids,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
    }


def location_tyre_count(db: Session, location_id: int) -> int:
    """Unsold tyres at one location, from the shared stock lots."""
    from app.services.inventory import unsold_at_location

    return unsold_at_location(db, location_id)


def _running_cost(location: Location) -> int:
    return location.rent_amount + location.power_amount + location.staff_amount + location.other_amount


def _inr(amount: int) -> str:
    negative = amount < 0
    digits = str(abs(amount))
    if len(digits) <= 3:
        grouped = digits
    else:
        head, tail = digits[:-3], digits[-3:]
        parts: list[str] = []
        while head:
            parts.append(head[-2:])
            head = head[:-2]
        grouped = ",".join(reversed(parts)) + "," + tail
    return ("−₹" if negative else "₹") + grouped


def _name_taken(db: Session, workshop_id: int, name: str, *, ignore_id: int | None) -> bool:
    query = db.query(Location.id).filter(
        Location.dealer_setup_id == workshop_id,
        Location.is_active.is_(True),
        func.lower(Location.name) == name.lower(),
    )
    if ignore_id is not None:
        query = query.filter(Location.id != ignore_id)
    return query.first() is not None


def _main_store(db: Session, workshop_id: int) -> Location:
    return (
        db.query(Location)
        .filter(Location.dealer_setup_id == workshop_id, Location.is_main.is_(True))
        .one()
    )


def _location_payload(
    location: Location,
    supplies_name: str | None = None,
    message: str | None = None,
) -> dict[str, object]:
    return {
        "id": location.id,
        "code": location.code,
        "name": location.name,
        "location_type": location.location_type,
        "is_active": location.is_active,
        "is_main": location.is_main,
        "address": location.address or "",
        "distance_km": location.distance_km,
        "supplies_location_id": location.supplies_location_id,
        "supplies_name": supplies_name,
        "rent": location.rent_amount,
        "power": location.power_amount,
        "staff": location.staff_amount,
        "other": location.other_amount,
        "tyre_count": 0,
        "stock_value": 0.0,
        "lots_recorded": False,
        "message": message,
    }


def _discount_payload(row: DiscountLimits) -> dict[str, Decimal]:
    return {
        "owner_percent": row.owner_percent,
        "manager_percent": row.manager_percent,
        "counter_percent": row.counter_percent,
        "accounts_percent": row.accounts_percent,
    }


def _raise_known_integrity(exc: IntegrityError) -> None:
    message = str(getattr(exc, "orig", exc))
    if "must keep one active owner" in message:
        raise AuthFailure(409, _LAST_OWNER) from exc
    constraint = getattr(getattr(getattr(exc, "orig", None), "diag", None), "constraint_name", "") or ""
    if "mobile" in constraint:
        raise AuthFailure(409, "That mobile number is already used.") from exc
    if "email" in constraint:
        raise AuthFailure(409, "That email is already used.") from exc
    raise exc


def _active_owner_count(db: Session, workshop_id: int) -> int:
    return (
        db.query(User)
        .filter(User.dealer_setup_id == workshop_id, User.role == "owner", User.is_active.is_(True))
        .count()
    )


def _guard_last_owner(db: Session, workshop_id: int, user: User, *, role: str, is_active: bool) -> None:
    was_active_owner = user.role == "owner" and user.is_active
    stays_active_owner = role == "owner" and is_active
    if was_active_owner and not stays_active_owner and _active_owner_count(db, workshop_id) <= 1:
        raise AuthFailure(409, _LAST_OWNER)


def _revoke_sessions(db: Session, user_id: int, now: datetime) -> None:
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .update({UserSession.revoked_at: now}, synchronize_session=False)
    )


def _taken(db: Session, column: object, value: object, *, except_id: int | None) -> bool:
    query = db.query(User).filter(column == value)
    if except_id is not None:
        query = query.filter(User.id != except_id)
    return query.one_or_none() is not None


def _assign_locations(db: Session, user: User, workshop_id: int, location_ids: list[int]) -> None:
    unique_ids: list[int] = []
    for location_id in location_ids:
        if location_id not in unique_ids:
            unique_ids.append(location_id)
    if not unique_ids:
        raise AuthFailure(422, "Choose at least one location.")
    rows = (
        db.query(Location)
        .filter(Location.dealer_setup_id == workshop_id, Location.id.in_(unique_ids))
        .all()
    )
    found = {row.id: row for row in rows}
    if len(found) != len(unique_ids):
        raise AuthFailure(422, "Choose a location in this workshop.")
    if any(not found[location_id].is_active for location_id in unique_ids):
        raise AuthFailure(422, "That location is switched off.")
    db.query(UserLocation).filter(UserLocation.user_id == user.id).delete(synchronize_session=False)
    for location_id in unique_ids:
        db.add(UserLocation(user_id=user.id, location_id=location_id))
    user.all_locations = False
    db.flush()


def _clear_locations(db: Session, user: User) -> None:
    db.query(UserLocation).filter(UserLocation.user_id == user.id).delete(synchronize_session=False)
    user.all_locations = True
    db.flush()


def _location_code(name: str) -> str:
    characters: list[str] = []
    for character in name.upper():
        if character.isalnum():
            characters.append(character)
        elif characters and characters[-1] != "-":
            characters.append("-")
    code = "".join(characters).strip("-")
    return (code or "LOCATION")[:40]


def _unique_location_code(db: Session, workshop_id: int, name: str) -> str:
    base = _location_code(name)
    candidate = base
    number = 2
    while (
        db.query(Location.id)
        .filter(Location.dealer_setup_id == workshop_id, Location.code == candidate)
        .one_or_none()
        is not None
    ):
        suffix = f"-{number}"
        candidate = f"{base[: 40 - len(suffix)]}{suffix}"
        number += 1
        if number > 100:
            raise AuthFailure(409, "Choose a different location name.")
    return candidate


def _limits_row(db: Session, workshop_id: int) -> DiscountLimits:
    row = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == workshop_id).one_or_none()
    if row is not None:
        return row
    row = DiscountLimits(
        dealer_setup_id=workshop_id,
        owner_percent=DEFAULT_DISCOUNTS["owner_percent"],
        manager_percent=DEFAULT_DISCOUNTS["manager_percent"],
        counter_percent=DEFAULT_DISCOUNTS["counter_percent"],
        accounts_percent=DEFAULT_DISCOUNTS["accounts_percent"],
    )
    db.add(row)
    db.flush()
    return row


def list_staff(db: Session, actor: User) -> dict[str, object]:
    rows = (
        db.query(User)
        .filter(User.dealer_setup_id == actor.dealer_setup_id)
        .order_by(User.name, User.id)
        .all()
    )
    return {"items": [_staff_payload(db, row) for row in rows]}


def create_staff(db: Session, actor: User, payload: StaffCreate) -> dict[str, object]:
    workshop_id = _lock(db)
    if _taken(db, User.mobile, payload.mobile, except_id=None):
        raise AuthFailure(409, "That mobile number is already used.")
    if payload.email is not None and _taken(db, User.email, payload.email, except_id=None):
        raise AuthFailure(409, "That email is already used.")
    now = datetime.now(UTC)
    generated = None if payload.password is not None else secrets.token_urlsafe(12)
    secret = payload.password if payload.password is not None else generated
    user = User(
        dealer_setup_id=workshop_id,
        name=payload.name,
        mobile=payload.mobile,
        email=payload.email,
        role=payload.role,
        password_hash=hash_password(secret or ""),
        password_set_at=now,
        must_change_password=True,
        all_locations=True,
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    if payload.all_locations:
        _clear_locations(db, user)
    else:
        _assign_locations(db, user, workshop_id, payload.location_ids)
    _record(
        db,
        workshop_id,
        "user.created",
        f"Created {payload.role}",
        actor_id=actor.id,
        subject_id=user.id,
    )
    body = _staff_payload(db, user)
    if generated is not None:
        body["temporary_password"] = generated
    return body


def update_staff(db: Session, actor: User, user_id: int, payload: StaffUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    user = db.query(User).filter(User.id == user_id, User.dealer_setup_id == workshop_id).one_or_none()
    if user is None:
        raise AuthFailure(404, "That person was not found.")
    fields = payload.model_fields_set
    new_role = payload.role if "role" in fields and payload.role is not None else user.role
    new_active = payload.is_active if "is_active" in fields and payload.is_active is not None else user.is_active
    _guard_last_owner(db, workshop_id, user, role=new_role, is_active=new_active)
    if "email" in fields and payload.email != user.email and payload.email is not None:
        if _taken(db, User.email, payload.email, except_id=user.id):
            raise AuthFailure(409, "That email is already used.")
    now = datetime.now(UTC)
    if "name" in fields and payload.name is not None and payload.name != user.name:
        user.name = payload.name
        _record(db, workshop_id, "user.updated", "Name changed", actor_id=actor.id, subject_id=user.id)
    if "email" in fields and payload.email != user.email:
        user.email = payload.email
        _record(db, workshop_id, "user.updated", "Email changed", actor_id=actor.id, subject_id=user.id)
    if new_role != user.role:
        user.role = new_role
        _record(
            db,
            workshop_id,
            "user.role_changed",
            "Role changed",
            actor_id=actor.id,
            subject_id=user.id,
        )
    locations_changed = _apply_location_change(db, user, workshop_id, payload, fields)
    if locations_changed:
        _record(
            db,
            workshop_id,
            "user.locations_changed",
            "Locations changed",
            actor_id=actor.id,
            subject_id=user.id,
        )
    if new_active != user.is_active:
        user.is_active = new_active
        if new_active:
            user.deactivated_at = None
            _record(db, workshop_id, "user.reactivated", "Switched on", actor_id=actor.id, subject_id=user.id)
        else:
            user.deactivated_at = now
            _revoke_sessions(db, user.id, now)
            _record(db, workshop_id, "user.deactivated", "Switched off", actor_id=actor.id, subject_id=user.id)
    user.updated_at = now
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    return _staff_payload(db, user)


def _apply_location_change(
    db: Session,
    user: User,
    workshop_id: int,
    payload: StaffUpdate,
    fields: set[str],
) -> bool:
    wants_all = payload.all_locations if "all_locations" in fields else None
    sent_ids = "location_ids" in fields
    if wants_all is True:
        if user.all_locations and not db.query(UserLocation).filter(UserLocation.user_id == user.id).first():
            return False
        _clear_locations(db, user)
        return True
    if wants_all is False or sent_ids:
        ids = payload.location_ids if sent_ids and payload.location_ids is not None else None
        if ids is None:
            if user.all_locations:
                raise AuthFailure(422, "Choose at least one location.")
            existing = [
                row[0]
                for row in db.query(UserLocation.location_id).filter(UserLocation.user_id == user.id).all()
            ]
            if not existing:
                raise AuthFailure(422, "Choose at least one location.")
            return False
        had_all = user.all_locations
        current = [
            row[0]
            for row in db.query(UserLocation.location_id)
            .filter(UserLocation.user_id == user.id)
            .order_by(UserLocation.location_id)
            .all()
        ]
        _assign_locations(db, user, workshop_id, ids)
        assigned = sorted(dict.fromkeys(ids))
        return had_all or assigned != current
    return False


def reset_staff_password(db: Session, actor: User, user_id: int) -> dict[str, object]:
    workshop_id = _lock(db)
    user = db.query(User).filter(User.id == user_id, User.dealer_setup_id == workshop_id).one_or_none()
    if user is None:
        raise AuthFailure(404, "That person was not found.")
    now = datetime.now(UTC)
    temporary = secrets.token_urlsafe(12)
    user.password_hash = hash_password(temporary)
    user.password_set_at = now
    user.must_change_password = True
    user.updated_at = now
    _revoke_sessions(db, user.id, now)
    _record(db, workshop_id, "user.password_reset", "Password reset", actor_id=actor.id, subject_id=user.id)
    body = _staff_payload(db, user)
    body["temporary_password"] = temporary
    return body


def _supply_name(db: Session, location: Location) -> str | None:
    if location.supplies_location_id is None:
        return None
    return db.query(Location.name).filter(Location.id == location.supplies_location_id).scalar()


def _apply_place(
    db: Session,
    workshop_id: int,
    location: Location,
    *,
    location_type: str,
    address: str,
    distance_km: Decimal | None,
    supplies_location_id: int | None,
    rent: int,
    power: int,
    staff: int,
    other: int,
) -> None:
    if location.is_main and location_type != "store":
        raise AuthFailure(409, "The main store stays a store.")
    location.location_type = location_type
    location.address = address
    location.rent_amount = rent
    location.power_amount = power
    location.staff_amount = staff
    location.other_amount = other
    if location_type != "godown":
        location.distance_km = None
        location.supplies_location_id = None
        return
    location.distance_km = Decimal("0") if distance_km is None else distance_km
    target_id = supplies_location_id
    if target_id is None:
        target_id = _main_store(db, workshop_id).id
    target = (
        db.query(Location)
        .filter(
            Location.id == target_id,
            Location.dealer_setup_id == workshop_id,
            Location.location_type == "store",
            Location.is_active.is_(True),
        )
        .one_or_none()
    )
    if target is None or (location.id is not None and target.id == location.id):
        raise AuthFailure(422, "Choose the store this godown supplies.")
    location.supplies_location_id = target.id


def list_locations(db: Session, actor: User) -> dict[str, object]:
    rows = (
        db.query(Location)
        .filter(Location.dealer_setup_id == actor.dealer_setup_id)
        .order_by(Location.is_main.desc(), Location.name, Location.id)
        .all()
    )
    from app.models.inventory import StockLot
    from app.services.inventory import stock_valuation

    valued = {
        item["location_id"]: item
        for item in stock_valuation(db, actor.dealer_setup_id)["locations"]
    }
    recorded = {
        location_id
        for (location_id,) in db.query(StockLot.location_id)
        .filter(StockLot.dealer_setup_id == actor.dealer_setup_id)
        .distinct()
    }
    items = []
    for row in rows:
        payload = _location_payload(row, _supply_name(db, row))
        stock = valued.get(row.id, {"quantity": 0, "value": 0.0})
        payload["tyre_count"] = stock["quantity"]
        payload["stock_value"] = stock["value"]
        payload["lots_recorded"] = row.id in recorded
        items.append(payload)
    return {"items": items}


def location_has_stock_history(db: Session, location_id: int) -> bool:
    from app.models.inventory import StockLot, StockMovement

    if db.query(StockLot.id).filter(StockLot.location_id == location_id).first() is not None:
        return True
    return db.query(StockMovement.id).filter(StockMovement.location_id == location_id).first() is not None


def create_location(
    db: Session,
    actor: User,
    payload: LocationCreate,
    *,
    announce: bool = True,
) -> dict[str, object]:
    workshop_id = _lock(db)
    if not payload.name:
        raise AuthFailure(422, "Enter a name.")
    if _name_taken(db, workshop_id, payload.name, ignore_id=None):
        raise AuthFailure(409, "A location with that name already exists.")
    location = Location(
        dealer_setup_id=workshop_id,
        code=_unique_location_code(db, workshop_id, payload.name),
        name=payload.name,
        location_type=payload.location_type,
        is_main=False,
        is_active=True,
    )
    _apply_place(
        db,
        workshop_id,
        location,
        location_type=payload.location_type,
        address=payload.address,
        distance_km=payload.distance_km,
        supplies_location_id=payload.supplies_location_id,
        rent=payload.rent,
        power=payload.power,
        staff=payload.staff,
        other=payload.other,
    )
    db.add(location)
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    if announce:
        kind = "store" if location.location_type == "store" else "godown"
        _record(
            db,
            workshop_id,
            "location.created",
            f"Added {kind} {location.name}",
            actor_id=actor.id,
            subject_id=None,
        )
    return _location_payload(
        location,
        _supply_name(db, location),
        f"{location.name} added. Move stock there from inward or a transfer.",
    )


def update_location(db: Session, actor: User, location_id: int, payload: LocationUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    location = (
        db.query(Location)
        .filter(Location.id == location_id, Location.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if location is None:
        raise AuthFailure(404, "That location was not found.")
    fields = payload.model_fields_set
    if "is_active" in fields and payload.is_active is False and location.is_main:
        raise AuthFailure(409, "The main store cannot be switched off.")
    previous_name = location.name
    previous_cost = _running_cost(location)
    if "name" in fields and payload.name is not None:
        if not payload.name:
            raise AuthFailure(422, "Enter a name.")
        if _name_taken(db, workshop_id, payload.name, ignore_id=location.id):
            raise AuthFailure(409, "A location with that name already exists.")
        location.name = payload.name
    place_fields = {"location_type", "address", "distance_km", "supplies_location_id", "rent", "power", "staff", "other"}
    if place_fields & fields:
        _apply_place(
            db,
            workshop_id,
            location,
            location_type=payload.location_type or location.location_type,
            address=payload.address if "address" in fields and payload.address is not None else location.address,
            distance_km=payload.distance_km if "distance_km" in fields else location.distance_km,
            supplies_location_id=(
                payload.supplies_location_id if "supplies_location_id" in fields else location.supplies_location_id
            ),
            rent=payload.rent if payload.rent is not None else location.rent_amount,
            power=payload.power if payload.power is not None else location.power_amount,
            staff=payload.staff if payload.staff is not None else location.staff_amount,
            other=payload.other if payload.other is not None else location.other_amount,
        )
    if "is_active" in fields and payload.is_active is not None:
        location.is_active = payload.is_active
    location.updated_at = datetime.now(UTC)
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    place_changed = "name" in fields or bool(place_fields & fields)
    if place_changed:
        detail = (
            f"Updated {location.name}"
            if previous_name == location.name
            else f"Renamed {previous_name} to {location.name}"
        )
        if previous_cost != _running_cost(location):
            detail += f" · running cost {_inr(_running_cost(location))} a month"
        _record(db, workshop_id, "location.updated", detail, actor_id=actor.id, subject_id=None)
    message = f"Saved. Stock and Tally now use “{location.name}”." if place_changed else None
    return _location_payload(location, _supply_name(db, location), message)


def _release_location_assignments(db: Session, location_id: int) -> None:
    rows = db.query(UserLocation).filter(UserLocation.location_id == location_id).all()
    user_ids = {row.user_id for row in rows}
    for row in rows:
        db.delete(row)
    db.flush()
    for user_id in user_ids:
        user = db.get(User, user_id)
        if user is None or user.all_locations:
            continue
        remaining = db.query(UserLocation.id).filter(UserLocation.user_id == user_id).count()
        if remaining == 0:
            user.all_locations = True


def remove_location(
    db: Session,
    actor: User,
    location_id: int,
    *,
    announce: bool = True,
) -> dict[str, str]:
    workshop_id = _lock(db)
    location = (
        db.query(Location)
        .filter(Location.id == location_id, Location.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if location is None:
        raise AuthFailure(404, "That location was not found.")
    if location.is_main:
        raise AuthFailure(409, "The main store cannot be removed.")
    held = location_tyre_count(db, location.id)
    if held:
        raise AuthFailure(409, f"{location.name} still has {held} tyres. Move them first.")
    if location_has_stock_history(db, location.id):
        raise AuthFailure(409, f"{location.name} has stock records and cannot be removed.")
    name = location.name
    db.query(Location).filter(Location.supplies_location_id == location.id).update(
        {Location.supplies_location_id: None},
        synchronize_session=False,
    )
    _release_location_assignments(db, location.id)
    db.delete(location)
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    if announce:
        _record(db, workshop_id, "location.removed", f"Removed {name}", actor_id=actor.id, subject_id=None)
    return {"message": f"{name} removed."}


def read_discount_limits(db: Session, actor: User) -> dict[str, Decimal]:
    workshop_id = _lock(db)
    return _discount_payload(_limits_row(db, workshop_id))


def update_discount_limits(db: Session, actor: User, payload: DiscountUpdate) -> dict[str, Decimal]:
    workshop_id = _lock(db)
    row = _limits_row(db, workshop_id)
    owner = _cents(payload.owner_percent)
    manager = _cents(payload.manager_percent)
    counter = _cents(payload.counter_percent)
    changed = (
        _cents(row.owner_percent) != owner
        or _cents(row.manager_percent) != manager
        or _cents(row.counter_percent) != counter
        or _cents(row.accounts_percent) != Decimal("0.00")
    )
    row.owner_percent = owner
    row.manager_percent = manager
    row.counter_percent = counter
    row.accounts_percent = Decimal("0.00")
    row.updated_at = datetime.now(UTC)
    if changed:
        _record(db, workshop_id, "discount.updated", "Discount caps updated", actor_id=actor.id, subject_id=None)
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_known_integrity(exc)
    return _discount_payload(row)


def list_activity(db: Session, actor: User, *, limit: int, offset: int) -> dict[str, object]:
    query = db.query(ActivityLog).filter(ActivityLog.dealer_setup_id == actor.dealer_setup_id)
    total = query.count()
    rows = query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).offset(offset).limit(limit).all()
    ids = {row.actor_user_id for row in rows} | {row.subject_user_id for row in rows}
    ids.discard(None)
    people = {
        row.id: (row.name, row.role)
        for row in db.query(User.id, User.name, User.role).filter(User.id.in_(ids)).all()
    } if ids else {}
    return {
        "items": [
            {
                "id": row.id,
                "action": row.action,
                "detail": row.detail,
                "created_at": row.created_at,
                "actor_user_id": row.actor_user_id,
                "actor_name": people.get(row.actor_user_id, (None, None))[0] if row.actor_user_id is not None else None,
                "actor_role": people.get(row.actor_user_id, (None, None))[1] if row.actor_user_id is not None else None,
                "subject_user_id": row.subject_user_id,
                "subject_name": people.get(row.subject_user_id, (None, None))[0] if row.subject_user_id is not None else None,
            }
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
