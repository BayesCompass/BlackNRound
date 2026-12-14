import { useState } from "react"
import { useOutletContext } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { createExpense, deleteExpense, updateExpense } from "../../services/setup"
import type { ExpenseDraft, PaymentMethod, RecurringExpense } from "../../types/setup"
import { errorMessage } from "../../utils/errors"
import { paymentLabel } from "../../utils/money"
import type { SetupController } from "./setupContext"
import { StepActions } from "./StepActions"

const methods: PaymentMethod[] = ["bank", "upi", "cash", "other"]

const fieldClass = "w-full rounded-md border border-black/15 bg-white px-3 py-2 text-sm"

function toDraft(expense: RecurringExpense): ExpenseDraft {
  return {
    name: expense.name,
    amount: expense.amount ?? "",
    due_day: String(expense.due_day),
    payment_method: expense.payment_method,
    is_active: expense.is_active,
  }
}

function draftsFrom(expenses: RecurringExpense[]): Record<number, ExpenseDraft> {
  return Object.fromEntries(expenses.map((expense) => [expense.id, toDraft(expense)]))
}

const emptyCustom: ExpenseDraft = {
  name: "",
  amount: "",
  due_day: "1",
  payment_method: "bank",
  is_active: true,
}

export function ExpensesPage() {
  useDocumentTitle("Monthly expenses")
  const { snapshot, refresh } = useOutletContext<SetupController>()
  const signature = snapshot.expenses.map((expense) => `${expense.id}:${expense.updated_at}:${expense.is_active}`).join("|")
  const [seen, setSeen] = useState(signature)
  const [drafts, setDrafts] = useState(() => draftsFrom(snapshot.expenses))
  const [rowMessage, setRowMessage] = useState<{ id: number; text: string; tone: "good" | "bad" } | null>(null)
  const [savingId, setSavingId] = useState<number | null>(null)
  const [custom, setCustom] = useState<ExpenseDraft>(emptyCustom)
  const [customMessage, setCustomMessage] = useState<string | null>(null)
  const [customTone, setCustomTone] = useState<"good" | "bad">("good")
  const [adding, setAdding] = useState(false)
  const [confirmingId, setConfirmingId] = useState<number | null>(null)

  if (signature !== seen) {
    setSeen(signature)
    setDrafts(draftsFrom(snapshot.expenses))
  }

  const step = snapshot.steps.find((item) => item.step_key === "recurring_expenses")

  function changeDraft(id: number, patch: Partial<ExpenseDraft>) {
    setDrafts((current) => ({ ...current, [id]: { ...current[id], ...patch } }))
  }

  async function persistAll() {
    for (const expense of snapshot.expenses) {
      const draft = drafts[expense.id]
      if (!draft) {
        continue
      }
      await updateExpense(expense.id, draft)
    }
  }

  async function saveOne(expense: RecurringExpense) {
    const draft = drafts[expense.id]
    if (!draft) {
      return
    }
    setSavingId(expense.id)
    setRowMessage(null)
    try {
      await updateExpense(expense.id, draft)
      await refresh()
      setRowMessage({ id: expense.id, tone: "good", text: "Saved." })
    } catch (error: unknown) {
      setRowMessage({ id: expense.id, tone: "bad", text: errorMessage(error, "This expense could not be saved.") })
    } finally {
      setSavingId(null)
    }
  }

  async function addCustom() {
    setAdding(true)
    setCustomMessage(null)
    try {
      await persistAll()
      await createExpense(custom)
      await refresh()
      setCustom(emptyCustom)
      setCustomTone("good")
      setCustomMessage("Custom expense added.")
    } catch (error: unknown) {
      setCustomTone("bad")
      setCustomMessage(errorMessage(error, "The expense could not be added."))
    } finally {
      setAdding(false)
    }
  }

  async function removeCustom(id: number) {
    setSavingId(id)
    setRowMessage(null)
    setCustomMessage(null)
    try {
      await deleteExpense(id)
      await refresh()
      setConfirmingId(null)
    } catch (error: unknown) {
      setRowMessage({ id, tone: "bad", text: errorMessage(error, "This expense could not be removed.") })
    } finally {
      setSavingId(null)
    }
  }

  return (
    <div>
      <h3 className="text-base font-semibold">Monthly expenses</h3>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        Enter the amount that leaves the business each month. Due day and payment method can be changed.
        This saves the template only. It does not post this month’s expenses, a profit and loss, a cash
        flow, or a daily reminder.
      </p>

      <div className="mt-5 space-y-4">
        {snapshot.expenses.map((expense) => {
          const draft = drafts[expense.id] ?? toDraft(expense)
          const canSwitchOff = expense.is_optional || !expense.is_system
          return (
            <article key={expense.id} className="rounded-lg border border-black/10 bg-white px-4 py-4 md:px-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold">{expense.name}</h4>
                <p className="text-xs uppercase tracking-wide text-stone-500">
                  {expense.is_system ? (expense.is_optional ? "Default · optional" : "Default") : "Custom"}
                </p>
              </div>
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                <label className="block text-sm">
                  <span className="text-stone-600">Name</span>
                  <input
                    value={draft.name}
                    onChange={(event) => changeDraft(expense.id, { name: event.target.value })}
                    className={`${fieldClass} mt-1`}
                  />
                </label>
                <label className="block text-sm">
                  <span className="text-stone-600">Monthly amount (INR)</span>
                  <input
                    inputMode="decimal"
                    value={draft.amount}
                    placeholder="Enter amount"
                    onChange={(event) => changeDraft(expense.id, { amount: event.target.value })}
                    className={`${fieldClass} mt-1`}
                  />
                </label>
                <label className="block text-sm">
                  <span className="text-stone-600">Due day</span>
                  <input
                    type="number"
                    min={1}
                    max={31}
                    value={draft.due_day}
                    onChange={(event) => changeDraft(expense.id, { due_day: event.target.value })}
                    className={`${fieldClass} mt-1`}
                  />
                </label>
                <label className="block text-sm">
                  <span className="text-stone-600">Paid from</span>
                  <select
                    value={draft.payment_method}
                    onChange={(event) =>
                      changeDraft(expense.id, { payment_method: event.target.value as PaymentMethod })
                    }
                    className={`${fieldClass} mt-1`}
                  >
                    {methods.map((method) => (
                      <option key={method} value={method}>
                        {paymentLabel(method)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <p className="mt-2 text-xs leading-5 text-stone-500">
                Day of the month. When reminders are added, a shorter month will use its last day.
              </p>
              {canSwitchOff ? (
                <label className="mt-3 flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={draft.is_active}
                    onChange={(event) => changeDraft(expense.id, { is_active: event.target.checked })}
                  />
                  Include in the monthly list
                </label>
              ) : null}
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={savingId === expense.id}
                  onClick={() => void saveOne(expense)}
                  className="rounded-md bg-[#161616] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"
                >
                  {savingId === expense.id ? "Saving…" : "Save"}
                </button>
                {!expense.is_system && confirmingId !== expense.id ? (
                  <button
                    type="button"
                    onClick={() => setConfirmingId(expense.id)}
                    className="rounded-md border border-black/15 bg-white px-3 py-2 text-sm"
                  >
                    Remove
                  </button>
                ) : null}
                {!expense.is_system && confirmingId === expense.id ? (
                  <button
                    type="button"
                    disabled={savingId === expense.id}
                    onClick={() => void removeCustom(expense.id)}
                    className="rounded-md border border-red-800 px-3 py-2 text-sm text-red-800"
                  >
                    Confirm remove
                  </button>
                ) : null}
              </div>
              {rowMessage?.id === expense.id ? (
                <p
                  className={`mt-2 text-sm ${rowMessage.tone === "good" ? "text-emerald-800" : "text-red-800"}`}
                  role="status"
                >
                  {rowMessage.text}
                </p>
              ) : null}
            </article>
          )
        })}
      </div>

      <section className="mt-6 rounded-lg border border-dashed border-black/15 bg-white px-4 py-4 md:px-5">
        <h4 className="text-sm font-semibold">Add an expense</h4>
        <p className="mt-1 text-sm text-stone-600">Use this for a monthly cost that is not in the default list.</p>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <label className="block text-sm">
            <span className="text-stone-600">Name</span>
            <input
              value={custom.name}
              onChange={(event) => setCustom({ ...custom, name: event.target.value })}
              className={`${fieldClass} mt-1`}
            />
          </label>
          <label className="block text-sm">
            <span className="text-stone-600">Monthly amount (INR)</span>
            <input
              inputMode="decimal"
              value={custom.amount}
              placeholder="Enter amount"
              onChange={(event) => setCustom({ ...custom, amount: event.target.value })}
              className={`${fieldClass} mt-1`}
            />
          </label>
          <label className="block text-sm">
            <span className="text-stone-600">Due day</span>
            <input
              type="number"
              min={1}
              max={31}
              value={custom.due_day}
              onChange={(event) => setCustom({ ...custom, due_day: event.target.value })}
              className={`${fieldClass} mt-1`}
            />
          </label>
          <label className="block text-sm">
            <span className="text-stone-600">Paid from</span>
            <select
              value={custom.payment_method}
              onChange={(event) => setCustom({ ...custom, payment_method: event.target.value as PaymentMethod })}
              className={`${fieldClass} mt-1`}
            >
              {methods.map((method) => (
                <option key={method} value={method}>
                  {paymentLabel(method)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button
          type="button"
          disabled={adding}
          onClick={() => void addCustom()}
          className="mt-3 rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-medium disabled:opacity-60"
        >
          {adding ? "Adding…" : "Add expense"}
        </button>
        {customMessage ? (
          <p className={`mt-2 text-sm ${customTone === "good" ? "text-emerald-800" : "text-red-800"}`} role="status">
            {customMessage}
          </p>
        ) : null}
      </section>

      {step ? (
        <StepActions
          stepKey={step.step_key}
          status={step.status}
          refresh={refresh}
          beforeAction={persistAll}
          completeLabel="Mark monthly expenses complete"
        />
      ) : null}
    </div>
  )
}
