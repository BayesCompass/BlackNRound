import { beforeEach, describe, expect, it, vi } from "vitest"
import { api } from "./api"
import { fetchCustomerIntelligence } from "./billing"

vi.mock("./api", () => ({
  api: { get: vi.fn() },
}))

const get = vi.mocked(api.get)

describe("fetchCustomerIntelligence", () => {
  beforeEach(() => {
    get.mockReset()
    get.mockResolvedValue({ data: { customer: { id: 4 } } })
  })

  it("requests the selected customer and omits blank optional parameters", async () => {
    await fetchCustomerIntelligence(4, { size: "  ", vehicle_no: "" })
    expect(get).toHaveBeenCalledWith("/billing/customers/4/intelligence", { params: {} })
  })

  it("passes trimmed size and vehicle parameters", async () => {
    await fetchCustomerIntelligence(4, { size: " 185/65 R15 ", vehicle_no: " KL 07 CD 1001 " })
    expect(get).toHaveBeenCalledWith("/billing/customers/4/intelligence", {
      params: { size: "185/65 R15", vehicle_no: "KL 07 CD 1001" },
    })
  })
})
