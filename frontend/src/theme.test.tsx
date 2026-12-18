import { readFileSync } from "node:fs"
import { join } from "node:path"
import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router"
import { describe, expect, it } from "vitest"
import { SetupProgress } from "./components/SetupProgress"
import { CrmLayout } from "./pages/CRM/CrmLayout"
import type { SetupSnapshot } from "./types/setup"

const snapshot: SetupSnapshot = {
  status: "in_progress",
  progress: { total: 2, completed: 0, skipped: 0, pending: 2 },
  steps: [
    {
      step_key: "recurring_expenses",
      title: "Monthly expenses",
      description: "Enter the monthly amount.",
      position: 1,
      status: "pending",
      path: "/setup/expenses",
    },
    {
      step_key: "review",
      title: "Review",
      description: "Check the saved expenses.",
      position: 2,
      status: "pending",
      path: "/setup/review",
    },
  ],
  expenses: [],
}

describe("canonical light theme", () => {
  it("uses the HTML light surface as the default", () => {
    const css = readFileSync(join(process.cwd(), "src/index.css"), "utf8")
    expect(css).toContain("--bg: #f1f2f8")
    expect(css).toContain("--surface: #ffffff")
    expect(css).toContain("--surface2: #f4f5fa")
    expect(css).toContain("--line: #e6e8f1")
    expect(css).toContain("--fg: #23253a")
    expect(css).toContain("--muted: #6c7088")
    expect(css).toContain("--side: #050506")
    expect(css).toContain("--brand: #f26a1b")
    expect(css).toContain("--hero: #0d0d10")
    expect(css).toContain("color-scheme: light")
    expect(css).not.toContain("color-scheme: dark")
    expect(css).not.toContain("--bg: #12131f")
  })

  it("draws the active CRM tab as a light pill", () => {
    render(
      <MemoryRouter initialEntries={["/crm/enquiries"]}>
        <CrmLayout />
      </MemoryRouter>,
    )
    const tab = screen.getByRole("tab", { name: "Enquiries" })
    expect(tab.className).toContain("on")
    expect(tab.className).not.toContain("#1c1e2e")
    expect(tab.className).not.toContain("#ebecf4")
    const css = readFileSync(join(process.cwd(), "src/index.css"), "utf8")
    expect(css).toContain(".subtabs a.on")
  })

  it("draws inactive setup steps on the light secondary surface", () => {
    render(
      <MemoryRouter initialEntries={["/setup/expenses"]}>
        <SetupProgress snapshot={snapshot} />
      </MemoryRouter>,
    )
    const review = screen.getByRole("link", { name: /Review/ })
    expect(review.className).toContain("bg-[#f4f5fa]")
    expect(review.className).toContain("text-[#23253a]")
    expect(review.className).not.toContain("#242739")
  })
})
