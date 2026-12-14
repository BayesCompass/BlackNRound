from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.crm import Enquiry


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


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
