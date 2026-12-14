import type { Enquiry, EnquiryDraft, EnquiryList, FollowUpDraft } from "../types/crm"
import { api } from "./api"

export type EnquiryQuery = {
  called?: "not" | "called" | "all"
  source?: string
  q?: string
}

export async function fetchEnquiries(query: EnquiryQuery, signal?: AbortSignal): Promise<EnquiryList> {
  const response = await api.get<EnquiryList>("/enquiries", { params: query, signal })
  return response.data
}

export async function createEnquiry(draft: EnquiryDraft): Promise<Enquiry> {
  const response = await api.post<Enquiry>("/enquiries", draft)
  return response.data
}

export async function markCalled(id: number): Promise<Enquiry> {
  const response = await api.post<Enquiry>(`/enquiries/${id}/mark-called`)
  return response.data
}

export async function addFollowUp(id: number, draft: FollowUpDraft): Promise<Enquiry> {
  const response = await api.post<Enquiry>(`/enquiries/${id}/calls`, draft)
  return response.data
}
