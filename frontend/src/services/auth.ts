import type { BootstrapStatus, SessionUser } from "../types/auth"
import { api } from "./api"

export async function fetchBootstrapStatus(): Promise<BootstrapStatus> {
  const response = await api.get<BootstrapStatus>("/auth/bootstrap-status")
  return response.data
}

export async function bootstrapOwner(body: { name: string; mobile: string; password: string }): Promise<SessionUser> {
  const response = await api.post<SessionUser>("/auth/bootstrap", body)
  return response.data
}

export async function signIn(mobile: string, password: string): Promise<void> {
  await api.post("/auth/login", { mobile, password })
}

export async function signOut(): Promise<void> {
  await api.post("/auth/logout")
}

export async function fetchSession(): Promise<SessionUser> {
  const response = await api.get<SessionUser>("/auth/me")
  return response.data
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await api.post("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  })
}
