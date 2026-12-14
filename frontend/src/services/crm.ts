import type {
  Enquiry,
  EnquiryDraft,
  EnquiryList,
  FollowUpDraft,
  PipelineAccount,
  PipelineAccountDraft,
  PipelineAccountPatch,
  PipelineCallDraft,
  PipelineList,
  PipelineSettings,
} from "../types/crm"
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

export async function fetchPipeline(signal?: AbortSignal): Promise<PipelineList> {
  const response = await api.get<PipelineList>("/pipeline", { signal })
  return response.data
}

export async function createPipelineAccount(draft: PipelineAccountDraft): Promise<PipelineAccount> {
  const response = await api.post<PipelineAccount>("/pipeline/accounts", draft)
  return response.data
}

export async function updatePipelineAccount(id: number, patch: PipelineAccountPatch): Promise<PipelineAccount> {
  const response = await api.patch<PipelineAccount>(`/pipeline/accounts/${id}`, patch)
  return response.data
}

export async function addPipelineCall(id: number, draft: PipelineCallDraft): Promise<PipelineAccount> {
  const response = await api.post<PipelineAccount>(`/pipeline/accounts/${id}/calls`, draft)
  return response.data
}

export async function updateWeeklyTarget(weeklyCallTarget: number): Promise<PipelineSettings> {
  const response = await api.patch<PipelineSettings>("/pipeline/settings", {
    weekly_call_target: weeklyCallTarget,
  })
  return response.data
}
