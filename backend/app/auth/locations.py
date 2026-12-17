"""Location checks for a route that already has a location id.

Nothing in CRM, Setup, or Simulation has a location column, so those routes are
not filtered and existing rows are not assigned to Shop. The following stay
unrestricted by location until their tables gain a location id:

- enquiry list, create, mark-called, and call logging
- pipeline list, account create and update, call logging, and the weekly target
- setup reads and the owner expense and step writes
- forecast and buy-ahead, which are calculations and do not read a location

Stock, bills, and purchases will call these helpers when those tables exist.
A counter assigned to Shop must not receive another location by asking for its id.
"""

from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import Location, User, UserLocation
from app.services.auth import reject_temporary_password


def visible_location_ids(db: Session, user: User) -> list[int]:
    """Active locations in this workshop that the user may see."""
    query = db.query(Location.id).filter(
        Location.dealer_setup_id == user.dealer_setup_id,
        Location.is_active.is_(True),
    )
    if not user.all_locations:
        assigned = db.query(UserLocation.location_id).filter(UserLocation.user_id == user.id)
        query = query.filter(Location.id.in_(assigned))
    return [row[0] for row in query.order_by(Location.id).all()]


def assert_location(db: Session, user: User, location_id: int) -> Location:
    """Allow an active location in the user's workshop and assignment. Otherwise 403."""
    reject_temporary_password(user)
    location = db.get(Location, location_id)
    if location is None or not location.is_active or location.dealer_setup_id != user.dealer_setup_id:
        raise AuthFailure(403, "You can't open this.")
    if user.all_locations:
        return location
    assigned = (
        db.query(UserLocation)
        .filter(UserLocation.user_id == user.id, UserLocation.location_id == location.id)
        .one_or_none()
    )
    if assigned is None:
        raise AuthFailure(403, "You can't open this.")
    return location
