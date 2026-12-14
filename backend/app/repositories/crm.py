from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.crm import CrmSettings, Enquiry, PipelineAccount


class EnquiryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, enquiry_id: int) -> Enquiry | None:
        statement = select(Enquiry).options(selectinload(Enquiry.calls)).where(Enquiry.id == enquiry_id)
        return self.db.scalar(statement)

    def list_between(
        self,
        date_from: date,
        date_to: date,
        *,
        called: str | None = None,
        source: str | None = None,
        q: str | None = None,
    ) -> list[Enquiry]:
        statement = (
            select(Enquiry)
            .options(selectinload(Enquiry.calls))
            .where(Enquiry.enquiry_date >= date_from, Enquiry.enquiry_date <= date_to)
        )
        if source is not None:
            statement = statement.where(Enquiry.source == source)
        if called == "not":
            statement = statement.where(~Enquiry.calls.any())
        elif called == "called":
            statement = statement.where(Enquiry.calls.any())
        if q:
            pattern = _like(q)
            statement = statement.where(
                or_(
                    Enquiry.customer_name.ilike(pattern, escape="\\"),
                    Enquiry.mobile.ilike(pattern, escape="\\"),
                    Enquiry.requirement.ilike(pattern, escape="\\"),
                )
            )
        statement = statement.order_by(Enquiry.enquiry_date.desc(), Enquiry.id.desc())
        return list(self.db.scalars(statement).unique())


class PipelineRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_settings(self) -> CrmSettings | None:
        return self.db.scalar(select(CrmSettings))

    def get(self, account_id: int) -> PipelineAccount | None:
        statement = (
            select(PipelineAccount)
            .options(selectinload(PipelineAccount.calls))
            .where(PipelineAccount.id == account_id)
        )
        return self.db.scalar(statement)

    def list_accounts(self, q: str | None = None) -> list[PipelineAccount]:
        statement = select(PipelineAccount).options(selectinload(PipelineAccount.calls))
        if q:
            pattern = _like(q)
            statement = statement.where(
                or_(
                    PipelineAccount.business_name.ilike(pattern, escape="\\"),
                    PipelineAccount.contact_name.ilike(pattern, escape="\\"),
                    PipelineAccount.mobile.ilike(pattern, escape="\\"),
                )
            )
        statement = statement.order_by(PipelineAccount.id.asc())
        return list(self.db.scalars(statement).unique())


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
