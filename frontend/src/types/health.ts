export type HealthReport = {
  status: "ok" | "degraded"
  service: string
  database: "ok" | "unavailable"
}
