import type {
  ActivityItem,
  BusinessProfile,
  BillingRules,
  DiscountLimits,
  SessionUser,
  StaffMember,
  Supplier,
  WorkshopLocation,
} from "../types/settings"
import { api } from "./api"

export async function fetchSession(): Promise<SessionUser> {
  const response = await api.get<SessionUser>("/auth/me")
  return response.data
}

export async function signIn(mobile: string, password: string): Promise<void> {
  await api.post("/auth/login", { mobile, password })
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await api.post("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

export async function fetchBusiness(): Promise<BusinessProfile> {
  const response = await api.get<BusinessProfile>("/settings/business")
  return response.data
}

export async function saveBusiness(body: {
  trade_name: string
  legal_name: string
  gstin: string
  phone: string
  email: string
  address: string
}): Promise<BusinessProfile> {
  const response = await api.put<BusinessProfile>("/settings/business", body)
  return response.data
}

export async function saveGst(body: {
  gst_filing: "Monthly" | "Quarterly"
  ca_name: string
  ca_email: string
}): Promise<BusinessProfile> {
  const response = await api.put<BusinessProfile>("/settings/gst", body)
  return response.data
}

export async function saveLogo(logo: string): Promise<BusinessProfile> {
  const response = await api.put<BusinessProfile>("/settings/logo", { logo })
  return response.data
}

export async function removeLogo(): Promise<BusinessProfile> {
  const response = await api.delete<BusinessProfile>("/settings/logo")
  return response.data
}

export async function finishWizard(body: {
  trade_name: string
  legal_name: string
  gstin: string
  phone: string
  address: string
  owner_name: string
  owner_mobile: string
  owner_email: string
  shop_name: string
  godown_names: string[]
  gst_filing: "Monthly" | "Quarterly"
  ca_name: string
  ca_email: string
}): Promise<BusinessProfile> {
  const response = await api.post<BusinessProfile>("/settings/wizard", body)
  return response.data
}

export async function fetchLocations(): Promise<WorkshopLocation[]> {
  const response = await api.get<{ items: WorkshopLocation[] }>("/locations")
  return response.data.items
}

export async function createLocation(body: Record<string, unknown>): Promise<WorkshopLocation> {
  const response = await api.post<WorkshopLocation>("/locations", body)
  return response.data
}

export async function updateLocation(id: number, body: Record<string, unknown>): Promise<WorkshopLocation> {
  const response = await api.patch<WorkshopLocation>(`/locations/${id}`, body)
  return response.data
}

export async function removeLocation(id: number): Promise<{ message: string }> {
  const response = await api.delete<{ message: string }>(`/locations/${id}`)
  return response.data
}

export async function fetchSuppliers(): Promise<Supplier[]> {
  const response = await api.get<{ items: Supplier[] }>("/suppliers")
  return response.data.items
}

export async function createSupplier(body: Record<string, unknown>): Promise<Supplier> {
  const response = await api.post<Supplier>("/suppliers", body)
  return response.data
}

export async function updateSupplier(id: number, body: Record<string, unknown>): Promise<Supplier> {
  const response = await api.patch<Supplier>(`/suppliers/${id}`, body)
  return response.data
}

export async function fetchStaff(): Promise<StaffMember[]> {
  const response = await api.get<{ items: StaffMember[] }>("/users")
  return response.data.items
}

export async function createStaff(body: Record<string, unknown>): Promise<StaffMember> {
  const response = await api.post<StaffMember>("/users", body)
  return response.data
}

export async function updateStaff(id: number, body: Record<string, unknown>): Promise<StaffMember> {
  const response = await api.patch<StaffMember>(`/users/${id}`, body)
  return response.data
}

export async function resetStaffPassword(id: number): Promise<StaffMember> {
  const response = await api.post<StaffMember>(`/users/${id}/reset-password`)
  return response.data
}

export async function fetchBillingRules(): Promise<BillingRules> {
  const response = await api.get<BillingRules>("/settings/billing-rules")
  return response.data
}

export async function saveBillingRules(body: {
  bill_prefix: string
  next_bill_number: number
  bill_footer: string
  owner_percent: string
  manager_percent: string
  counter_percent: string
}): Promise<BillingRules> {
  const response = await api.put<BillingRules>("/settings/billing-rules", body)
  return response.data
}

export async function fetchDiscounts(): Promise<DiscountLimits> {
  const response = await api.get<DiscountLimits>("/settings/discount-limits")
  return response.data
}

export async function fetchActivity(): Promise<ActivityItem[]> {
  const response = await api.get<{ items: ActivityItem[] }>("/activity", { params: { limit: 60, offset: 0 } })
  return response.data.items
}
