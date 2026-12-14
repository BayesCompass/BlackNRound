from datetime import date, datetime
from zoneinfo import ZoneInfo

WORKSHOP_ZONE = ZoneInfo("Asia/Kolkata")


def workshop_today() -> date:
    """The workshop's current calendar day."""
    return datetime.now(WORKSHOP_ZONE).date()
