export const PAYMENT_METHODS = ["Cash", "UPI", "Card", "Bank transfer", "Cheque"] as const

export type PaymentMethod = (typeof PAYMENT_METHODS)[number]
