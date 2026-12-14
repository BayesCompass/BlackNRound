import type { PaymentMethod } from "../types/setup"

const methodLabels: Record<PaymentMethod, string> = {
  bank: "Bank",
  upi: "UPI",
  cash: "Cash",
  other: "Other",
}

export function paymentLabel(method: PaymentMethod): string {
  return methodLabels[method]
}

export function formatInr(amount: string | null): string {
  if (amount === null || amount.trim() === "") {
    return "Amount not set"
  }
  const value = Number(amount)
  if (Number.isNaN(value)) {
    return amount
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
  }).format(value)
}

export function ordinalDay(day: number): string {
  const mod100 = day % 100
  if (mod100 >= 11 && mod100 <= 13) {
    return `${day}th`
  }
  switch (day % 10) {
    case 1:
      return `${day}st`
    case 2:
      return `${day}nd`
    case 3:
      return `${day}rd`
    default:
      return `${day}th`
  }
}
