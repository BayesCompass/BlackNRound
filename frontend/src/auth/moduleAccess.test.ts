import { describe, expect, it } from "vitest"
import { canOpenPath, firstAllowedPath, moduleForPath } from "./moduleAccess"

describe("module access", () => {
  it("maps paths to the backend module keys", () => {
    expect(moduleForPath("/")).toBe("dashboard")
    expect(moduleForPath("/crm/pipeline")).toBe("crm")
    expect(moduleForPath("/setup/expenses")).toBe("settings")
    expect(moduleForPath("/inward")).toBe("inward")
  })

  it("hides modules that are not in the session list", () => {
    const counter = ["billing", "crm", "complaints", "analytics"]
    expect(canOpenPath(counter, "/inward", "counter")).toBe(false)
    expect(canOpenPath(counter, "/crm/enquiries", "counter")).toBe(true)
    expect(canOpenPath(counter, "/setup", "counter")).toBe(false)
    expect(canOpenPath(["dashboard"], "/setup", "manager")).toBe(true)
  })

  it("sends a role to its first allowed module", () => {
    expect(firstAllowedPath(["billing", "crm"])).toBe("/billing")
    expect(firstAllowedPath(["products", "inward", "settings"])).toBe("/products")
  })
})
