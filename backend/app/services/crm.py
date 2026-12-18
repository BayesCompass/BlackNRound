from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.models.crm import (
    BUSINESS_TYPES,
    ENQUIRY_SOURCES,
    LOST_REASONS,
    PIPELINE_OUTCOMES,
    PIPELINE_STAGES,
    Enquiry,
    EnquiryCall,
    PipelineAccount,
    PipelineCall,
)
from app.repositories.crm import EnquiryRepository, PipelineRepository
from app.schemas.crm import (
    EnquiryCallCreate,
    EnquiryCallRead,
    EnquiryCreate,
    EnquiryList,
    EnquiryRead,
    EnquirySummary,
    PeriodCount,
    PipelineAccountCreate,
    PipelineAccountRead,
    PipelineAccountUpdate,
    PipelineCallCreate,
    PipelineCallRead,
    PipelineList,
    PipelineSettingsRead,
    PipelineSettingsUpdate,
    PipelineSummary,
    SourceCount,
    WeekWindow,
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

    def create_enquiry(self, payload: EnquiryCreate, *, mobile_required: bool = True) -> EnquiryRead:
        today = workshop_today()
        enquiry_date = payload.enquiry_date or today
        if enquiry_date > today:
            raise CrmError(422, "Enquiry date cannot be in the future.")
        mobile = _clean_mobile(payload.mobile) if mobile_required else _clean_optional_mobile(payload.mobile or "")
        enquiry = Enquiry(
            enquiry_date=enquiry_date,
            customer_name=_clean_name(payload.customer_name),
            mobile=mobile,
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


OPEN_STAGES = ("lead", "contacted", "quote")
SETTINGS_MISSING = "CRM settings are not in the database. Apply migrations and try again."


class PipelineService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PipelineRepository(db)

    def list_accounts(self, q: str | None) -> PipelineList:
        settings = self._settings()
        search = (q or "").strip() or None
        accounts = self.repo.list_accounts()
        items = self.repo.list_accounts(search) if search else accounts
        return PipelineList(
            weekly_call_target=settings.weekly_call_target,
            summary=_pipeline_summary(accounts, settings.weekly_call_target, workshop_today()),
            items=[_account_read(account) for account in items],
        )

    def create_account(self, payload: PipelineAccountCreate) -> PipelineAccountRead:
        account = PipelineAccount(
            business_name=_clean_business_name(payload.business_name),
            business_type=_required_code(payload.business_type, BUSINESS_TYPES),
            contact_name=_clean_text(payload.contact_name, 120),
            mobile=_clean_optional_mobile(payload.mobile),
            vehicle_count=_clean_count(payload.vehicle_count, 100_000, "Enter a vehicle count from 0 to 100000."),
            tyres_per_year=_clean_count(payload.tyres_per_year, 1_000_000, "Enter tyres a year from 0 to 1000000."),
            current_supplier=_clean_supplier(payload.current_supplier),
            stage="lead",
            next_follow_up=workshop_today(),
            updated_at=datetime.now(UTC),
        )
        self.db.add(account)
        self.db.flush()
        return self._present(account.id)

    def update_account(self, account_id: int, payload: PipelineAccountUpdate) -> PipelineAccountRead:
        account = self._require(account_id)
        sent = payload.model_dump(exclude_unset=True)
        updates: dict[str, object] = {}
        if "business_name" in sent:
            updates["business_name"] = _clean_business_name(sent["business_name"])
        if "business_type" in sent:
            updates["business_type"] = _required_code(sent["business_type"], BUSINESS_TYPES)
        if "contact_name" in sent:
            updates["contact_name"] = _clean_text(sent["contact_name"], 120)
        if "mobile" in sent:
            updates["mobile"] = _clean_optional_mobile(sent["mobile"])
        if "vehicle_count" in sent:
            updates["vehicle_count"] = _clean_count(
                sent["vehicle_count"],
                100_000,
                "Enter a vehicle count from 0 to 100000.",
            )
        if "tyres_per_year" in sent:
            updates["tyres_per_year"] = _clean_count(
                sent["tyres_per_year"],
                1_000_000,
                "Enter tyres a year from 0 to 1000000.",
            )
        if "current_supplier" in sent:
            updates["current_supplier"] = _clean_supplier(sent["current_supplier"])
        new_stage = _required_code(sent["stage"], PIPELINE_STAGES) if "stage" in sent else None
        changed = False
        for key, value in updates.items():
            if getattr(account, key) != value:
                setattr(account, key, value)
                changed = True
        if new_stage == "lost":
            if account.stage != "lost":
                account.stage = "lost"
                changed = True
            if account.next_follow_up is not None:
                account.next_follow_up = None
                changed = True
        elif new_stage is not None and new_stage != account.stage:
            previous = account.stage
            account.stage = new_stage
            changed = True
            if previous == "lost" and account.next_follow_up is None:
                account.next_follow_up = workshop_today() + timedelta(days=7)
        if changed:
            account.updated_at = datetime.now(UTC)
        self.db.flush()
        return self._present(account.id)

    def add_call(self, account_id: int, payload: PipelineCallCreate) -> PipelineAccountRead:
        account = self._require(account_id)
        outcome = _required_code(payload.outcome, PIPELINE_OUTCOMES)
        stage = _required_code(payload.stage, PIPELINE_STAGES)
        follow_up = (payload.follow_up or "").strip()
        if follow_up not in FOLLOW_UP_OFFSETS:
            raise CrmError(422, "Choose a valid value.")
        note = _clean_text(payload.note, 500)
        if outcome == "won":
            stage = "won"
        elif outcome == "lost":
            stage = "lost"
        next_follow_up = None if stage == "lost" else _follow_up_date(follow_up)
        self.db.add(
            PipelineCall(
                pipeline_account_id=account.id,
                call_date=workshop_today(),
                outcome=outcome,
                note=note,
            )
        )
        account.stage = stage
        account.next_follow_up = next_follow_up
        account.updated_at = datetime.now(UTC)
        self.db.flush()
        return self._present(account.id)

    def update_target(self, payload: PipelineSettingsUpdate) -> PipelineSettingsRead:
        settings = self._settings()
        sent = payload.model_dump(exclude_unset=True)
        target = sent.get("weekly_call_target")
        if not isinstance(target, int) or isinstance(target, bool) or target < 1:
            raise CrmError(422, "Weekly call target must be at least 1.")
        if settings.weekly_call_target != target:
            settings.weekly_call_target = target
            settings.updated_at = datetime.now(UTC)
            self.db.flush()
        return PipelineSettingsRead(weekly_call_target=settings.weekly_call_target)

    def _settings(self):
        settings = self.repo.get_settings()
        if settings is None:
            raise CrmError(503, SETTINGS_MISSING)
        return settings

    def _require(self, account_id: int) -> PipelineAccount:
        account = self.repo.get(account_id)
        if account is None:
            raise CrmError(404, "That business is not in the pipeline.")
        return account

    def _present(self, account_id: int) -> PipelineAccountRead:
        self.db.expire_all()
        return _account_read(self._require(account_id))


def _clean_business_name(value: object) -> str:
    cleaned = value.strip() if isinstance(value, str) else ""
    if not cleaned or len(cleaned) > 160:
        raise CrmError(422, "Enter the business name.")
    return cleaned


def _clean_optional_mobile(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) != 10 or digits[0] not in "6789":
        raise CrmError(422, "Enter a 10-digit mobile number, or leave the phone blank.")
    return digits


def _clean_count(value: object, maximum: int, message: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > maximum:
        raise CrmError(422, message)
    return value


def _clean_supplier(value: object) -> str:
    cleaned = value.strip() if isinstance(value, str) else ""
    if not cleaned:
        return "Not known"
    if len(cleaned) > 160:
        raise CrmError(422, "Choose a valid value.")
    return cleaned


def _pipeline_summary(accounts: list[PipelineAccount], target: int, today: date) -> PipelineSummary:
    due_today = 0
    overdue = 0
    open_tyres = 0
    open_count = 0
    won_count = 0
    stuck_counts = {stage: 0 for stage in OPEN_STAGES}
    largest_id = None
    largest_tyres = -1
    for account in accounts:
        if account.stage != "lost" and account.next_follow_up == today:
            due_today += 1
        if account.stage != "lost" and account.next_follow_up is not None and account.next_follow_up < today:
            overdue += 1
        if account.stage == "won":
            won_count += 1
            continue
        if account.stage not in OPEN_STAGES:
            continue
        open_tyres += account.tyres_per_year
        open_count += 1
        if account.next_follow_up is not None and account.next_follow_up < today:
            stuck_counts[account.stage] += 1
        if account.tyres_per_year > largest_tyres or (
            account.tyres_per_year == largest_tyres and (largest_id is None or account.id < largest_id)
        ):
            largest_tyres = account.tyres_per_year
            largest_id = account.id
    stuck_stage = None
    stuck_count = 0
    for stage in OPEN_STAGES:
        if stuck_counts[stage] > stuck_count:
            stuck_stage = stage
            stuck_count = stuck_counts[stage]
    weeks = _week_windows(today, accounts)
    calls_this_week = weeks[-1].calls
    calls_last_week = weeks[-2].calls
    return PipelineSummary(
        calls_this_week=calls_this_week,
        calls_last_week=calls_last_week,
        target_met=calls_this_week >= target,
        shortfall=max(target - calls_this_week, 0),
        due_today=due_today,
        overdue=overdue,
        open_tyres_per_year=open_tyres,
        open_account_count=open_count,
        won_account_count=won_count,
        stuck_stage=stuck_stage,
        stuck_count=stuck_count,
        largest_open_account_id=largest_id,
        weeks=weeks,
    )


def _week_windows(today: date, accounts: list[PipelineAccount]) -> list[WeekWindow]:
    windows = []
    for index in range(8):
        end = today - timedelta(days=(7 - index) * 7)
        start = end - timedelta(days=6)
        calls = sum(
            1
            for account in accounts
            for call in account.calls
            if start <= call.call_date <= end
        )
        windows.append(WeekWindow(start=start, end=end, calls=calls))
    return windows


def _account_read(account: PipelineAccount) -> PipelineAccountRead:
    calls = sorted(account.calls, key=lambda call: (call.call_date, call.id))
    call_reads = [
        PipelineCallRead(id=call.id, call_date=call.call_date, outcome=call.outcome, note=call.note) for call in calls
    ]
    return PipelineAccountRead(
        id=account.id,
        business_name=account.business_name,
        business_type=account.business_type,
        contact_name=account.contact_name,
        mobile=account.mobile,
        vehicle_count=account.vehicle_count,
        tyres_per_year=account.tyres_per_year,
        current_supplier=account.current_supplier,
        stage=account.stage,
        next_follow_up=account.next_follow_up,
        call_count=len(call_reads),
        last_call=call_reads[-1] if call_reads else None,
        calls=call_reads,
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
