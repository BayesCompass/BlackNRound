from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.setup import OnboardingStep, RecurringExpense
from app.repositories.setup import SetupRepository
from app.schemas.setup import ExpenseCreate, ExpenseRead, ExpenseWrite, SetupProgress, SetupSnapshot, StepRead
from app.setup_defaults import DEFAULT_STEPS


class SetupError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class SetupService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SetupRepository(db)

    def snapshot(self) -> SetupSnapshot:
        setup = self.repo.get_setup()
        if setup is None:
            raise SetupError(503, "Dealer setup is not in the database. Apply migrations and try again.")
        steps = self.repo.list_steps(setup.id)
        expenses = self.repo.list_expenses(setup.id)
        paths = {step["step_key"]: step["path"] for step in DEFAULT_STEPS}
        return SetupSnapshot(
            status=setup.status,  # type: ignore[arg-type]
            progress=self._progress(steps),
            steps=[
                StepRead(
                    step_key=step.step_key,
                    title=step.title,
                    description=step.description,
                    position=step.position,
                    status=step.status,  # type: ignore[arg-type]
                    path=paths.get(step.step_key, "/setup"),
                )
                for step in steps
            ],
            expenses=[ExpenseRead.model_validate(expense) for expense in expenses],
        )

    def update_expense(self, expense_id: int, payload: ExpenseWrite) -> SetupSnapshot:
        setup = self._require_setup()
        expense = self.repo.get_expense(expense_id, setup.id)
        if expense is None:
            raise SetupError(404, "That expense is not in the setup.")
        if self.repo.expense_name_taken(setup.id, payload.name, ignore_id=expense.id):
            raise SetupError(409, "An expense with that name is already on the monthly list.")
        if expense.is_system and not expense.is_optional and not payload.is_active:
            raise SetupError(
                422,
                "This default expense stays on the monthly list. Change its name, amount, due day, or payment method.",
            )
        expense.name = payload.name
        expense.amount = payload.amount
        expense.due_day = payload.due_day
        expense.payment_method = payload.payment_method
        if expense.is_optional or not expense.is_system:
            expense.is_active = payload.is_active
        self._touch(expense)
        return self.snapshot()

    def create_expense(self, payload: ExpenseCreate) -> SetupSnapshot:
        setup = self._require_setup()
        if self.repo.expense_name_taken(setup.id, payload.name):
            raise SetupError(409, "An expense with that name is already on the monthly list.")
        expense = RecurringExpense(
            dealer_setup_id=setup.id,
            code=None,
            name=payload.name,
            amount=payload.amount,
            due_day=payload.due_day,
            payment_method=payload.payment_method,
            currency_code="INR",
            is_optional=False,
            is_system=False,
            is_active=True,
            sort_order=self.repo.next_sort_order(setup.id),
        )
        self.db.add(expense)
        try:
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            raise SetupError(409, "An expense with that name is already on the monthly list.") from exc
        self._touch_setup()
        return self.snapshot()

    def delete_expense(self, expense_id: int) -> SetupSnapshot:
        setup = self._require_setup()
        expense = self.repo.get_expense(expense_id, setup.id)
        if expense is None:
            raise SetupError(404, "That expense is not in the setup.")
        if expense.is_system:
            raise SetupError(
                409,
                "Default expenses stay in the setup. Turn off Loan EMI if it does not apply, or edit the details.",
            )
        self.db.delete(expense)
        self.db.flush()
        self._touch_setup()
        return self.snapshot()

    def skip_step(self, step_key: str) -> SetupSnapshot:
        step = self._require_step(step_key)
        if step.status == "completed":
            raise SetupError(409, "This step is already complete. Resume it if you want to change it.")
        now = datetime.now(UTC)
        step.status = "skipped"
        step.skipped_at = now
        step.completed_at = None
        step.updated_at = now
        self._refresh_setup_status(now)
        return self.snapshot()

    def resume_step(self, step_key: str) -> SetupSnapshot:
        step = self._require_step(step_key)
        now = datetime.now(UTC)
        step.status = "pending"
        step.skipped_at = None
        step.completed_at = None
        step.updated_at = now
        self._refresh_setup_status(now)
        return self.snapshot()

    def complete_step(self, step_key: str) -> SetupSnapshot:
        setup = self._require_setup()
        step = self.repo.get_step(setup.id, step_key)
        if step is None:
            raise SetupError(404, "That setup step does not exist.")
        if step.step_key == "recurring_expenses":
            missing = [
                expense.name
                for expense in self.repo.list_expenses(setup.id)
                if expense.is_active and expense.amount is None
            ]
            if missing:
                raise SetupError(
                    422,
                    f"Enter a monthly amount for {_join_names(missing)}. You can skip this step and resume it later.",
                )
        now = datetime.now(UTC)
        step.status = "completed"
        step.completed_at = now
        step.skipped_at = None
        step.updated_at = now
        self._refresh_setup_status(now)
        return self.snapshot()

    def _require_setup(self):
        setup = self.repo.get_setup()
        if setup is None:
            raise SetupError(503, "Dealer setup is not in the database. Apply migrations and try again.")
        return setup

    def _require_step(self, step_key: str) -> OnboardingStep:
        setup = self._require_setup()
        step = self.repo.get_step(setup.id, step_key)
        if step is None:
            raise SetupError(404, "That setup step does not exist.")
        return step

    def _touch(self, expense: RecurringExpense) -> None:
        expense.updated_at = datetime.now(UTC)
        self._touch_setup()

    def _touch_setup(self) -> None:
        setup = self._require_setup()
        setup.updated_at = datetime.now(UTC)
        self.db.flush()

    def _refresh_setup_status(self, now: datetime) -> None:
        setup = self._require_setup()
        steps = self.repo.list_steps(setup.id)
        if steps and all(step.status == "completed" for step in steps):
            setup.status = "completed"
            if setup.completed_at is None:
                setup.completed_at = now
        else:
            setup.status = "in_progress"
            setup.completed_at = None
        setup.updated_at = now
        self.db.flush()

    @staticmethod
    def _progress(steps: list[OnboardingStep]) -> SetupProgress:
        return SetupProgress(
            total=len(steps),
            completed=sum(step.status == "completed" for step in steps),
            skipped=sum(step.status == "skipped" for step in steps),
            pending=sum(step.status == "pending" for step in steps),
        )


def _join_names(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"
