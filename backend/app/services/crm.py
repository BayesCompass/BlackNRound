from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.models.crm import ENQUIRY_SOURCES, LOST_REASONS, Enquiry, EnquiryCall
from app.repositories.crm import EnquiryRepository
from app.schemas.crm import (
    EnquiryCallCreate,
    EnquiryCallRead,
    EnquiryCreate,
    EnquiryList,
    EnquiryRead,
    EnquirySummary,
    PeriodCount,
    SourceCount,
)
from app.utils.dates import workshop_today

FOLLOW_UP_OUTCOMES = ("will_come_in", "call_again_later", "no_answer", "not_buying")
FOLLOW_UP_OFFSETS = {
    "tomorrow": 1,
    "in_3_days": 3,
    "in_a_week": 7,
    "in_2_weeks": 14,
    "in_a_month": 30,
    "no_follow_up": None,
}
CALLED_FILTERS = ("not", "called", "all")


class CrmError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class EnquiryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = EnquiryRepository(db)

    def list_enquiries(
        self,
        *,
        called: str,
        source: str | None,
        q: str | None,
        date_from: date | None,
        date_to: date | None,
    ) -> EnquiryList:
        called_filter = called.strip() if called else "all"
        if called_filter not in CALLED_FILTERS:
            raise CrmError(422, "Choose a valid value.")
        source_filter = _optional_code(source, ENQUIRY_SOURCES)
        search = (q or "").strip() or None
        start, end, label = _resolve_range(date_from, date_to)
        today = workshop_today()
        week_start = today - timedelta(days=6)
        summary_rows = self.repo.list_between(start, end)
        week_rows = self.repo.list_between(week_start, today)
        items = self.repo.list_between(start, end, called=called_filter, source=source_filter, q=search)
        return EnquiryList(
            period_label=label,
            date_from=start,
            date_to=end,
            summary=_summary(summary_rows, week_rows),
            items=[_read(enquiry) for enquiry in items],
        )

    def create_enquiry(self, payload: EnquiryCreate) -> EnquiryRead:
        today = workshop_today()
        enquiry_date = payload.enquiry_date or today
        if enquiry_date > today:
            raise CrmError(422, "Enquiry date cannot be in the future.")
        enquiry = Enquiry(
            enquiry_date=enquiry_date,
            customer_name=_clean_name(payload.customer_name),
            mobile=_clean_mobile(payload.mobile),
            source=_required_code(payload.source, ENQUIRY_SOURCES),
            requirement=_clean_text(payload.requirement, 240),
            status="open",
            lost_reason=None,
            next_follow_up=None,
            updated_at=datetime.now(UTC),
        )
        self.db.add(enquiry)
        self.db.flush()
        return self._present(enquiry.id)

    def mark_called(self, enquiry_id: int) -> EnquiryRead:
        enquiry = self._require(enquiry_id)
        if enquiry.status == "lost":
            raise CrmError(409, "This enquiry is already closed.")
        if enquiry.calls:
            return _read(enquiry)
        self.db.add(
            EnquiryCall(
                enquiry_id=enquiry.id,
                call_date=workshop_today(),
                outcome="called",
                lost_reason=None,
                next_follow_up=None,
                note=None,
            )
        )
        self._touch(enquiry)
        self.db.flush()
        return self._present(enquiry.id)

    def add_call(self, enquiry_id: int, payload: EnquiryCallCreate) -> EnquiryRead:
        enquiry = self._require(enquiry_id)
        if enquiry.status == "lost":
            raise CrmError(409, "This enquiry is already closed.")
        outcome = _required_code(payload.outcome, FOLLOW_UP_OUTCOMES)
        follow_up = (payload.follow_up or "").strip()
        if follow_up not in FOLLOW_UP_OFFSETS:
            raise CrmError(422, "Choose a valid value.")
        note = _clean_text(payload.note, 500)
        next_follow_up = _follow_up_date(follow_up)
        lost_reason = None
        if outcome == "not_buying":
            lost_reason = _lost_reason(payload.lost_reason)
            next_follow_up = None
            enquiry.status = "lost"
            enquiry.lost_reason = lost_reason
            enquiry.next_follow_up = None
        else:
            enquiry.next_follow_up = next_follow_up
        self.db.add(
            EnquiryCall(
                enquiry_id=enquiry.id,
                call_date=workshop_today(),
                outcome=outcome,
                lost_reason=lost_reason,
                next_follow_up=next_follow_up,
                note=note,
            )
        )
        self._touch(enquiry)
        self.db.flush()
        return self._present(enquiry.id)

    def _require(self, enquiry_id: int) -> Enquiry:
        enquiry = self.repo.get(enquiry_id)
        if enquiry is None:
            raise CrmError(404, "That enquiry is not in the list.")
        return enquiry

    def _present(self, enquiry_id: int) -> EnquiryRead:
        self.db.expire_all()
        return _read(self._require(enquiry_id))

    def _touch(self, enquiry: Enquiry) -> None:
        enquiry.updated_at = datetime.now(UTC)


def _clean_name(value: str | None) -> str:
    cleaned = (value or "").strip()
    if not cleaned or len(cleaned) > 120:
        raise CrmError(422, "Enter a name.")
    return cleaned


def _clean_mobile(value: str | None) -> str:
    digits = "".join(character for character in (value or "") if character.isdigit())
    if len(digits) != 10 or digits[0] not in "6789":
        raise CrmError(422, "Enter a 10-digit mobile number.")
    return digits


def _clean_text(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        raise CrmError(422, "Choose a valid value.")
    return cleaned


def _optional_code(value: str | None, allowed: tuple[str, ...]) -> str | None:
    if value is None or not value.strip():
        return None
    return _required_code(value, allowed)


def _required_code(value: str | None, allowed: tuple[str, ...]) -> str:
    cleaned = (value or "").strip()
    if cleaned not in allowed:
        raise CrmError(422, "Choose a valid value.")
    return cleaned


def _lost_reason(value: str | None) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise CrmError(422, "Choose why they are not buying.")
    if cleaned not in LOST_REASONS:
        raise CrmError(422, "Choose a valid value.")
    return cleaned


def _follow_up_date(choice: str) -> date | None:
    offset = FOLLOW_UP_OFFSETS[choice]
    if offset is None:
        return None
    return workshop_today() + timedelta(days=offset)


def _resolve_range(date_from: date | None, date_to: date | None) -> tuple[date, date, str]:
    today = workshop_today()
    month_start = today.replace(day=1)
    start = date_from or month_start
    end = date_to or today
    if start > end:
        raise CrmError(422, "The start date is after the end date.")
    if start == month_start and end == today:
        label = "This month"
    else:
        label = f"{start.isoformat()} to {end.isoformat()}"
    return start, end, label


def _called_percent(called: int, total: int) -> int:
    if total == 0:
        return 0
    share = (Decimal(called) * Decimal(100) / Decimal(total)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(share)


def _period_count(enquiries: list[Enquiry]) -> PeriodCount:
    called = sum(1 for enquiry in enquiries if enquiry.calls)
    total = len(enquiries)
    return PeriodCount(
        enquiry_count=total,
        called_count=called,
        not_called_count=total - called,
    )


def _summary(period_rows: list[Enquiry], week_rows: list[Enquiry]) -> EnquirySummary:
    period = _period_count(period_rows)
    by_source: list[SourceCount] = []
    top_source = None
    top_count = 0
    for source in ENQUIRY_SOURCES:
        rows = [enquiry for enquiry in period_rows if enquiry.source == source]
        counts = _period_count(rows)
        by_source.append(
            SourceCount(
                source=source,
                enquiry_count=counts.enquiry_count,
                called_count=counts.called_count,
                not_called_count=counts.not_called_count,
            )
        )
        if counts.enquiry_count > top_count:
            top_count = counts.enquiry_count
            top_source = source
    return EnquirySummary(
        enquiry_count=period.enquiry_count,
        called_count=period.called_count,
        not_called_count=period.not_called_count,
        called_percent=_called_percent(period.called_count, period.enquiry_count),
        last_seven_days=_period_count(week_rows),
        by_source=by_source,
        top_source=top_source,
    )


def _read(enquiry: Enquiry) -> EnquiryRead:
    calls = sorted(enquiry.calls, key=lambda call: (call.call_date, call.id))
    return EnquiryRead(
        id=enquiry.id,
        enquiry_date=enquiry.enquiry_date,
        customer_name=enquiry.customer_name,
        mobile=enquiry.mobile,
        source=enquiry.source,
        requirement=enquiry.requirement,
        status=enquiry.status,
        lost_reason=enquiry.lost_reason,
        next_follow_up=enquiry.next_follow_up,
        called=bool(calls),
        first_call_date=calls[0].call_date if calls else None,
        calls=[
            EnquiryCallRead(
                id=call.id,
                call_date=call.call_date,
                outcome=call.outcome,
                lost_reason=call.lost_reason,
                next_follow_up=call.next_follow_up,
                note=call.note,
            )
            for call in calls
        ],
    )
