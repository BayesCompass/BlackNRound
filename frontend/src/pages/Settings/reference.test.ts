import { describe, expect, it } from "vitest"
import { creditDays, loginDigits, validLoginMobile } from "./reference"

describe("Settings field checks", () => {
  it("keeps a login mobile as 10 digits starting with 6 to 9", () => {
    expect(loginDigits("90000 00401")).toBe("9000000401")
    expect(validLoginMobile("90000 00401")).toBe(true)
    expect(validLoginMobile("1234567890")).toBe(false)
    expect(validLoginMobile("900000040")).toBe(false)
  })

  it("rejects credit days that are not a whole number", () => {
    expect(creditDays("30")).toBe(30)
    expect(creditDays("0")).toBe(0)
    expect(creditDays("")).toBeNull()
    expect(creditDays("12.5")).toBeNull()
    expect(creditDays("-1")).toBeNull()
    expect(creditDays("abc")).toBeNull()
  })
})