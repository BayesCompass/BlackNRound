import axios from "axios"

const configured = import.meta.env.VITE_API_BASE_URL
const baseURL =
  typeof configured === "string" && configured.length > 0 ? configured : "/api/v1"

export const api = axios.create({
  baseURL,
  timeout: 8000,
  headers: { Accept: "application/json" },
  withCredentials: true,
})
