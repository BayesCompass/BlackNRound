export type DashboardKpi = {
  label: string
  value: string | null
  detail: string
  available: boolean
  to: string
  icon: string
  tone: string
  alert?: boolean
}

export type DashboardReminderRow = {
  text: string
  note: string
  note_alert: boolean
  value: string
  action: { label: string; to: string } | null
}

export type DashboardReminder = {
  title: string
  tone: string
  icon: string
  subtitle: string
  rows: DashboardReminderRow[]
  footer: { label: string; to: string }[]
}

export type DashboardScheme = {
  id: number
  brand_code: string
  brand_color: string
  name: string
  period: string
  gift: string
  progress: number
  progress_label: string
  remaining_label: string
  days_left: number
  weekly_label: string
  stake_label: string
  on_pace: boolean
  pace_label: string
  bar: string
}

export type DashboardSnapshot = {
  see_cost: boolean
  setup: { done: number; total: number; next: string } | null
  kpis: DashboardKpi[]
  gst: {
    items: { form: string; period: string; due_label: string }[]
    days: number
    soon: boolean
  } | null
  reminders: DashboardReminder[]
  schemes: DashboardScheme[]
}
