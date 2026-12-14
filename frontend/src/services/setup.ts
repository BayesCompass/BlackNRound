import type { ExpenseDraft, SetupSnapshot } from "../types/setup"
import { api } from "./api"

export async function fetchSetup(signal?: AbortSignal): Promise<SetupSnapshot> {
  const response = await api.get<SetupSnapshot>("/setup", { signal })
  return response.data
}

function expenseBody(draft: ExpenseDraft) {
  const amount = draft.amount.trim()
  return {
    name: draft.name,
    amount: amount === "" ? null : amount,
    due_day: Number(draft.due_day),
    payment_method: draft.payment_method,
    is_active: draft.is_active,
  }
}

export async function updateExpense(id: number, draft: ExpenseDraft): Promise<SetupSnapshot> {
  const response = await api.patch<SetupSnapshot>(`/setup/expenses/${id}`, expenseBody(draft))
  return response.data
}

export async function createExpense(draft: ExpenseDraft): Promise<SetupSnapshot> {
  const response = await api.post<SetupSnapshot>("/setup/expenses", expenseBody(draft))
  return response.data
}

export async function deleteExpense(id: number): Promise<SetupSnapshot> {
  const response = await api.delete<SetupSnapshot>(`/setup/expenses/${id}`)
  return response.data
}

export async function skipStep(stepKey: string): Promise<SetupSnapshot> {
  const response = await api.post<SetupSnapshot>(`/setup/steps/${stepKey}/skip`)
  return response.data
}

export async function resumeStep(stepKey: string): Promise<SetupSnapshot> {
  const response = await api.post<SetupSnapshot>(`/setup/steps/${stepKey}/resume`)
  return response.data
}

export async function completeStep(stepKey: string): Promise<SetupSnapshot> {
  const response = await api.post<SetupSnapshot>(`/setup/steps/${stepKey}/complete`)
  return response.data
}
