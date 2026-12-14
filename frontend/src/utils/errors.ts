import axios from "axios"

export function errorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string" && detail.length > 0) {
      return detail
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0]
      if (first && typeof first === "object" && "msg" in first && typeof first.msg === "string") {
        return first.msg
      }
    }
    if (!error.response) {
      return "The API did not respond."
    }
  }
  return fallback
}
