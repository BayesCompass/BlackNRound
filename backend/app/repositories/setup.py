from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.setup import DealerSetup, OnboardingStep, RecurringExpense


class SetupRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_setup(self) -> DealerSetup | None:
        return self.db.scalar(select(DealerSetup))

    def list_steps(self, dealer_setup_id: int) -> list[OnboardingStep]:
        statement = (
            select(OnboardingStep)
            .where(OnboardingStep.dealer_setup_id == dealer_setup_id)
            .order_by(OnboardingStep.position, OnboardingStep.id)
        )
        return list(self.db.scalars(statement))

    def get_step(self, dealer_setup_id: int, step_key: str) -> OnboardingStep | None:
        statement = select(OnboardingStep).where(
            OnboardingStep.dealer_setup_id == dealer_setup_id,
            OnboardingStep.step_key == step_key,
        )
        return self.db.scalar(statement)

    def list_expenses(self, dealer_setup_id: int) -> list[RecurringExpense]:
        statement = (
            select(RecurringExpense)
            .where(RecurringExpense.dealer_setup_id == dealer_setup_id)
            .order_by(RecurringExpense.sort_order, RecurringExpense.id)
        )
        return list(self.db.scalars(statement))

    def get_expense(self, expense_id: int, dealer_setup_id: int) -> RecurringExpense | None:
        statement = select(RecurringExpense).where(
            RecurringExpense.id == expense_id,
            RecurringExpense.dealer_setup_id == dealer_setup_id,
        )
        return self.db.scalar(statement)

    def expense_name_taken(self, dealer_setup_id: int, name: str, ignore_id: int | None = None) -> bool:
        statement = select(RecurringExpense.id).where(
            RecurringExpense.dealer_setup_id == dealer_setup_id,
            func.lower(RecurringExpense.name) == name.strip().lower(),
        )
        if ignore_id is not None:
            statement = statement.where(RecurringExpense.id != ignore_id)
        return self.db.scalar(statement) is not None

    def next_sort_order(self, dealer_setup_id: int) -> int:
        statement = select(RecurringExpense.sort_order).where(RecurringExpense.dealer_setup_id == dealer_setup_id)
        current = list(self.db.scalars(statement))
        if not current:
            return 1
        return max(current) + 1
