import { useOutletContext } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { formatInr, ordinalDay, paymentLabel } from "../../utils/money"
import type { SetupController } from "./setupContext"
import { StepActions } from "./StepActions"

export function ReviewPage() {
  useDocumentTitle("Review setup")
  const { snapshot, refresh } = useOutletContext<SetupController>()
  const step = snapshot.steps.find((item) => item.step_key === "review")
  const missing = snapshot.expenses.filter((expense) => expense.is_active && expense.amount === null)

  return (
    <div>
      <h3 className="text-base font-semibold">Review</h3>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        These are the monthly expense settings stored for this workshop. Later, the same rows can generate
        each month’s expense, feed profit and loss and cash flow, and drive a reminder on the due day.
        None of that runs yet.
      </p>

      {missing.length > 0 ? (
        <p className="mt-4 text-sm text-red-800" role="status">
          Still missing an amount: {missing.map((expense) => expense.name).join(", ")}. Open monthly expenses
          to fill them in, or skip that step and come back.
        </p>
      ) : (
        <p className="mt-4 text-sm text-emerald-800" role="status">
          Every included expense has an amount.
        </p>
      )}

      <ul className="mt-4 divide-y divide-black/10 rounded-lg border border-black/10 bg-white">
        {snapshot.expenses.map((expense) => (
          <li key={expense.id} className="px-4 py-3 text-sm md:flex md:items-center md:justify-between md:gap-4">
            <div>
              <p className="font-medium">{expense.name}</p>
              <p className="text-stone-600">
                Due {ordinalDay(expense.due_day)} · {paymentLabel(expense.payment_method)}
                {expense.is_active ? "" : " · Left out"}
              </p>
            </div>
            <p className="mt-1 font-medium md:mt-0">{formatInr(expense.amount)}</p>
          </li>
        ))}
      </ul>

      {step ? (
        <StepActions
          stepKey={step.step_key}
          status={step.status}
          refresh={refresh}
          completeLabel="Finish review"
        />
      ) : null}
    </div>
  )
}
