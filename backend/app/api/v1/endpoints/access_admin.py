from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_owner
from app.db.session import get_db
from app.models.access import User
from app.schemas.access_admin import (
    ActivityPage,
    DiscountRead,
    DiscountUpdate,
    LocationCreate,
    LocationList,
    LocationRead,
    LocationUpdate,
    StaffCreate,
    StaffCreated,
    StaffList,
    StaffMember,
    StaffUpdate,
)
from app.services import access_admin

router = APIRouter(dependencies=[Depends(require_owner)])


@router.get("/users", response_model=StaffList)
def list_users(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return access_admin.list_staff(db, actor)


@router.post("/users", response_model=StaffCreated, status_code=201, response_model_exclude_none=True)
def create_user(
    payload: StaffCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.create_staff(db, actor, payload)


@router.patch("/users/{user_id}", response_model=StaffMember)
def update_user(
    user_id: int,
    payload: StaffUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.update_staff(db, actor, user_id, payload)


@router.post("/users/{user_id}/reset-password", response_model=StaffCreated)
def reset_password(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.reset_staff_password(db, actor, user_id)


@router.get("/locations", response_model=LocationList)
def list_locations(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return access_admin.list_locations(db, actor)


@router.post("/locations", response_model=LocationRead, status_code=201)
def create_location(
    payload: LocationCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.create_location(db, actor, payload)


@router.patch("/locations/{location_id}", response_model=LocationRead)
def update_location(
    location_id: int,
    payload: LocationUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.update_location(db, actor, location_id, payload)


@router.delete("/locations/{location_id}")
def remove_location(
    location_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.remove_location(db, actor, location_id)


@router.get("/settings/discount-limits", response_model=DiscountRead)
def read_discounts(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return access_admin.read_discount_limits(db, actor)


@router.put("/settings/discount-limits", response_model=DiscountRead)
def update_discounts(
    payload: DiscountUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.update_discount_limits(db, actor, payload)


@router.get("/activity", response_model=ActivityPage)
def list_events(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return access_admin.list_activity(db, actor, limit=limit, offset=offset)
