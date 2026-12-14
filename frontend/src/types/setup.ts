export type PaymentMethod = "bank" | "upi" | "cash" | "other"

export type StepStatus = "pending" | "skipped" | "completed"

export type SetupStatus = "in_progress" | "completed"

export type RecurringExpense = {
  id: number
  code: string | null
  name: string
  amount: string | null
  due_day: number
  payment_method: PaymentMethod
  currency_code: string
  is_optional: boolean
  is_system: boolean
  is_active: boolean
  sort_order: number
  updated_at: string
}

export type OnboardingStep = {
  step_key: string
  title: string
  description: string
  position: number
  status: StepStatus
  path: string
}

export type SetupSnapshot = {
  status: SetupStatus
  progress: {
    total: number
    completed: number
    skipped: number
    pending: number
  }
  steps: OnboardingStep[]
  expenses: RecurringExpense[]
}

export type ExpenseDraft = {
  name: string
  amount: string
  due_day: string
  payment_method: PaymentMethod
  is_active: boolean
}
