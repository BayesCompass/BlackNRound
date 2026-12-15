import { useEffect, useState } from "react"
import axios from "axios"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchSetup } from "../../services/setup"
import { runForecast } from "../../services/simulation"
import type { ForecastRequest, ForecastResponse } from "../../types/simulation"
import type { SetupSnapshot } from "../../types/setup"
import { errorMessage } from "../../utils/errors"
import { CashFlowChart } from "./CashFlowChart"
import {
  emptyDraft,
  fieldIssues,
  forecastPayload,
  groupedRupees,
  horizonPhrase,
  horizons,
  levelFields,
  openingCash,
  swingForLevel,
  requiredExpenseTotal,
  shortRupee,
  swingFields,
  swingReadout,
  type FieldIssue,
  type ForecastDraft,
  type LevelKey,
  type MoneyKey,
  type SwingKey,
} from "./forecastForm"

const cardClass =
  "rounded-[14px] border border-[#e6e8f1] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)] sm:p-[18px]"
const inputClass =
  "w-full rounded-lg border border-[#e6e8f1] bg-white px-2.5 py-1.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f26a1b]"

const help = {
  customer_balance: "What customers owe today, before GST. Used once, in month one.",
  credit_outstanding:
    "The ongoing credit level you want to carry. Month-one cash changes by the opening customer balance minus this average. Collecting the book down to a lower average brings cash in. Planning to extend more credit takes cash out. Later months do not repeat this adjustment.",
  supplier_balance:
    "What is owed to suppliers today, before GST. It is paid across the supplier-day delay. It is not the cost of tyres bought during the forecast.",
} as const

export function SimulationPage() {
  useDocumentTitle("Simulation")
  const [tab, setTab] = useState<"plan" | "buy">("plan")
  const [draft, setDraft] = useState<ForecastDraft>(emptyDraft)
  const [setup, setSetup] = useState<SetupSnapshot | null>(null)
  const [setupError, setSetupError] = useState(false)
  const [result, setResult] = useState<{ key: string; response: ForecastResponse } | null>(null)
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null)
  const [showTable, setShowTable] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    fetchSetup(controller.signal)
      .then((snapshot) => {
        if (!controller.signal.aborted) {
          setSetup(snapshot)
          setSetupError(false)
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || axios.isCancel(error)) {
          return
        }
        if (!controller.signal.aborted) {
          setSetupError(true)
        }
      })
    return () => controller.abort()
  }, [])

  const payload = forecastPayload(draft)
  const requestKey = payload ? JSON.stringify(payload) : ""
  const response = result?.key === requestKey ? result.response : null
  const runError = failure?.key === requestKey ? failure.message : null

  useEffect(() => {
    if (requestKey === "") {
      return
    }
    const controller = new AbortController()
    const body = JSON.parse(requestKey) as ForecastRequest
    runForecast(body, controller.signal)
      .then((next) => {
        if (!controller.signal.aborted) {
          setResult({ key: requestKey, response: next })
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || axios.isCancel(error)) {
          return
        }
        setFailure({ key: requestKey, message: errorMessage(error, "The forecast could not be run.") })
      })
    return () => controller.abort()
  }, [requestKey])

  const issues = fieldIssues(draft)
  const suggestion = setup ? requiredExpenseTotal(setup.expenses) : null
  const cashToday = openingCash(draft.money.cash_in_hand, draft.money.bank_balance)

  function setLevel(key: LevelKey, value: string) {
    setDraft((current) => ({ ...current, levels: { ...current.levels, [key]: value } }))
  }

  function setMoney(key: MoneyKey, value: string) {
    setDraft((current) => ({
      ...current,
      fixedSource: key === "fixed_expenses" ? "entered" : current.fixedSource,
      money: { ...current.money, [key]: value },
    }))
  }

  function setSwing(key: SwingKey, value: number) {
    setDraft((current) => ({ ...current, swings: { ...current.swings, [key]: value } }))
  }

  function applySuggestion() {
    if (!suggestion?.ready) {
      return
    }
    const total = suggestion.total
    setDraft((current) => ({
      ...current,
      fixedSource: "setup",
      money: { ...current.money, fixed_expenses: total },
    }))
  }

  return (
    <div>
      <header>
        <h2 className="font-display text-[23px] font-semibold tracking-[-0.2px]">Simulation</h2>
        <p className="mt-1 text-sm text-[#6c7088]">Plan month by month, or test a price change before you buy.</p>
      </header>

      <div className="mt-4 flex gap-1.5 overflow-x-auto pb-0.5" role="tablist" aria-label="Simulation">
        <TabButton active={tab === "plan"} onClick={() => setTab("plan")}>
          Month by month
        </TabButton>
        <TabButton active={tab === "buy"} onClick={() => setTab("buy")}>
          Price change: buy ahead?
        </TabButton>
      </div>

      {tab === "buy" ? (
        <section className={`mt-4 ${cardClass}`}>
          <h3 className="text-[15px] font-semibold">Price change: buy ahead?</h3>
          <p className="mt-2 text-sm">This part is not available yet.</p>
          <p className="mt-1 text-sm text-[#6c7088]">
            The price-change calculation has not been built. Nothing here reads a catalogue or places an order.
          </p>
        </section>
      ) : (
        <div className="mt-4">
          <div className="mb-3 flex justify-end">
            <button
              type="button"
              className="rounded-[9px] border border-[#e6e8f1] bg-white px-3 py-1.5 text-[13px] text-[#23253a]"
              onClick={() => {
                setDraft(emptyDraft())
                setShowTable(false)
              }}
            >
              Reset
            </button>
          </div>

          <div className="grid items-start gap-4 lg:grid-cols-2">
            <section className={cardClass}>
              <h3 className="text-[15px] font-semibold">
                Each month <span className="font-sans text-xs font-normal text-[#6c7088]">expected and how much it can swing</span>
              </h3>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)] sm:items-center sm:gap-x-3 sm:gap-y-2.5">
                <FieldHeading>Quantities</FieldHeading>
                <FieldHeading>Expected</FieldHeading>
                <FieldHeading>Can swing</FieldHeading>
                {levelFields.map((field, index) => {
                  const previous = levelFields[index - 1]
                  const swingKey = swingForLevel[field.key]
                  const swing = swingFields.find((item) => item.key === swingKey)
                  const issue = issues.find((item) => item.key === field.key && item.kind === "invalid")
                  return (
                    <LevelRow
                      key={field.key}
                      showGroup={field.group === "Values" && previous?.group !== "Values"}
                      label={field.label}
                      value={draft.levels[field.key]}
                      issue={issue}
                      hint={field.key === "purchase_cost" ? "Ex-GST" : field.key === "margin_percent" ? "From −20 to 60" : undefined}
                      swing={
                        swing
                          ? {
                              label: swing.label,
                              value: draft.swings[swing.key],
                              min: swing.min,
                              max: swing.max,
                              step: swing.step,
                              text: swingReadout(draft.swings[swing.key], swing.unit),
                              onChange: (value) => setSwing(swing.key, value),
                            }
                          : null
                      }
                      onValue={(value) => setLevel(field.key, value)}
                    />
                  )
                })}
              </div>
            </section>

            <section className={cardClass}>
              <h3 className="text-[15px] font-semibold">Money</h3>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                <MoneyField
                  label="Cash in hand (₹)"
                  value={draft.money.cash_in_hand}
                  issue={issues.find((item) => item.key === "cash_in_hand" && item.kind === "invalid")}
                  onChange={(value) => setMoney("cash_in_hand", value)}
                />
                <MoneyField
                  label="Bank balance (₹)"
                  value={draft.money.bank_balance}
                  issue={issues.find((item) => item.key === "bank_balance" && item.kind === "invalid")}
                  onChange={(value) => setMoney("bank_balance", value)}
                />
                <div>
                  <p className="text-sm text-[#6c7088]">Cash + bank today</p>
                  <p className="pt-1.5 font-display text-xl font-semibold tabular-nums">
                    {cashToday == null ? "Enter both figures" : shortRupee(cashToday)}
                  </p>
                </div>
              </div>
              <p className="mt-2 text-xs text-[#6c7088]">Type today’s cash in hand and bank balance. Neither figure is assumed.</p>

              <label className="mt-3 block text-sm" htmlFor="forecast-horizon">
                Forecast horizon
                <select
                  id="forecast-horizon"
                  className={`${inputClass} mt-1`}
                  value={draft.horizon}
                  onChange={(event) =>
                    setDraft((current) => ({ ...current, horizon: event.target.value as ForecastDraft["horizon"] }))
                  }
                >
                  <option value="">Choose</option>
                  {horizons.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="mt-4 grid gap-3">
                <MoneyField
                  label="Fixed expenses a month"
                  value={draft.money.fixed_expenses}
                  issue={issues.find((item) => item.key === "fixed_expenses" && item.kind === "invalid")}
                  onChange={(value) => setMoney("fixed_expenses", value)}
                />
                {draft.money.fixed_expenses.trim() !== "" ? (
                  <p className="text-xs text-[#6c7088]">
                    {draft.fixedSource === "setup" ? "Filled from Dealer Setup. You can change it." : "Entered for this forecast."}
                  </p>
                ) : null}
                <Suggestion setupError={setupError} suggestion={suggestion} onApply={applySuggestion} />

                <MoneyField
                  label="Opening customer balance (ex-GST)"
                  value={draft.money.customer_balance}
                  help={help.customer_balance}
                  issue={issues.find((item) => item.key === "customer_balance" && item.kind === "invalid")}
                  onChange={(value) => setMoney("customer_balance", value)}
                />
                <MoneyField
                  label="Average credit outstanding (ex-GST)"
                  value={draft.money.credit_outstanding}
                  help={help.credit_outstanding}
                  issue={issues.find((item) => item.key === "credit_outstanding" && item.kind === "invalid")}
                  onChange={(value) => setMoney("credit_outstanding", value)}
                />
                <MoneyField
                  label="Opening supplier balance (ex-GST)"
                  value={draft.money.supplier_balance}
                  help={help.supplier_balance}
                  issue={issues.find((item) => item.key === "supplier_balance" && item.kind === "invalid")}
                  onChange={(value) => setMoney("supplier_balance", value)}
                />
                <MoneyField
                  label="We pay suppliers in"
                  value={draft.money.supplier_days}
                  hint="Whole days, 0–90"
                  issue={issues.find((item) => item.key === "supplier_days" && item.kind === "invalid")}
                  onChange={(value) => setMoney("supplier_days", value)}
                />
                <MoneyField
                  label="Cost of holding stock"
                  value={draft.money.holding_cost_percent}
                  hint="Percent a year, 0–30"
                  issue={issues.find((item) => item.key === "holding_cost_percent" && item.kind === "invalid")}
                  onChange={(value) => setMoney("holding_cost_percent", value)}
                />
              </div>
              <p className="mt-3 text-xs text-[#6c7088]">
                Before GST. Nothing here is written to the books. There is no column of figures from past bills.
              </p>
            </section>
          </div>

          <ForecastReadout
            issues={issues}
            running={requestKey !== "" && response == null && runError == null}
            error={runError}
            result={response}
            showTable={showTable}
            onToggleTable={() => setShowTable((value) => !value)}
          />
        </div>
      )}
    </div>
  )
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      className={`rounded-full px-3.5 py-2 text-[13.5px] whitespace-nowrap ${
        active
          ? "border border-[#e6e8f1] bg-white font-semibold text-[#23253a] shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]"
          : "text-[#6c7088]"
      }`}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

function FieldHeading({ children }: { children: string }) {
  return <span className="hidden text-[11px] font-semibold tracking-[0.7px] text-[#6c7088] uppercase sm:block">{children}</span>
}

function LevelRow({
  showGroup,
  label,
  value,
  hint,
  issue,
  swing,
  onValue,
}: {
  showGroup: boolean
  label: string
  value: string
  hint?: string
  issue?: FieldIssue
  swing: {
    label: string
    value: number
    min: number
    max: number
    step: number
    text: string
    onChange: (value: number) => void
  } | null
  onValue: (value: string) => void
}) {
  const id = `level-${label.replace(/\s+/g, "-").toLowerCase()}`
  return (
    <>
      {showGroup ? <FieldHeading>Values</FieldHeading> : null}
      {showGroup ? <span className="hidden sm:block" /> : null}
      {showGroup ? <span className="hidden sm:block" /> : null}
      <div>
        <label className="text-[13px] font-semibold" htmlFor={id}>
          {label}
        </label>
        {hint ? <p className="mt-0.5 text-[11.5px] font-normal text-[#6c7088]">{hint}</p> : null}
      </div>
      <input
        id={id}
        className={`${inputClass} ${issue ? "border-[#d9365a]" : ""}`}
        inputMode="decimal"
        aria-invalid={issue ? true : undefined}
        value={value}
        onChange={(event) => onValue(event.target.value)}
      />
      {swing ? (
        <label className="grid gap-1.5 text-[12.5px] text-[#6c7088]">
          <span className="flex justify-between gap-2">
            <span className="sr-only">{swing.label}</span>
            <b className="ml-auto text-[#23253a]">{swing.text}</b>
          </span>
          <input
            type="range"
            aria-label={swing.label}
            min={swing.min}
            max={swing.max}
            step={swing.step}
            value={swing.value}
            className="w-full accent-[#f26a1b]"
            onChange={(event) => swing.onChange(Number(event.target.value))}
          />
        </label>
      ) : (
        <span />
      )}
      {issue ? <p className="text-xs text-[#d9365a] sm:col-span-3">{issue.message}</p> : null}
    </>
  )
}

function MoneyField({
  label,
  value,
  hint,
  help,
  issue,
  onChange,
}: {
  label: string
  value: string
  hint?: string
  help?: string
  issue?: FieldIssue
  onChange: (value: string) => void
}) {
  const id = `money-${label.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}`
  const noteId = hint ? `${id}-hint` : help ? `${id}-note` : undefined
  return (
    <div>
      <label className="text-sm" htmlFor={id}>
        {label}
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="mt-0.5 text-xs text-[#6c7088]">
          {hint}
        </p>
      ) : null}
      <input
        id={id}
        className={`${inputClass} mt-1 ${issue ? "border-[#d9365a]" : ""}`}
        inputMode="decimal"
        aria-invalid={issue ? true : undefined}
        aria-describedby={noteId}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      {help ? (
        <p id={`${id}-note`} className="mt-1 text-xs text-[#6c7088]">
          {help}
        </p>
      ) : null}
      {issue ? <p className="mt-1 text-xs text-[#d9365a]">{issue.message}</p> : null}
    </div>
  )
}

function Suggestion({
  setupError,
  suggestion,
  onApply,
}: {
  setupError: boolean
  suggestion: ReturnType<typeof requiredExpenseTotal> | null
  onApply: () => void
}) {
  if (setupError) {
    return <p className="text-xs text-[#6c7088]">Dealer Setup could not be loaded, so no expense total is suggested.</p>
  }
  if (!suggestion) {
    return null
  }
  if (suggestion.ready) {
    return (
      <div className="rounded-xl bg-[#f4f5fa] p-3">
        <p className="text-sm">
          Suggested from Dealer Setup <b className="font-display">{groupedRupees(suggestion.total)}</b>
        </p>
        <p className="mt-1 text-xs text-[#6c7088]">
          This adds the required monthly expenses. It stays out of the forecast until you use it. Optional expenses are not included.
          You can change the figure afterwards.
        </p>
        <button type="button" className="mt-2 rounded-[9px] bg-[#23253a] px-3 py-1.5 text-[13px] text-white" onClick={onApply}>
          Use this total
        </button>
      </div>
    )
  }
  if (suggestion.missing.length > 0) {
    return (
      <p className="text-xs text-[#6c7088]">
        Enter an amount for {suggestion.missing.join(", ")} in Dealer Setup before a total can be suggested.
      </p>
    )
  }
  return <p className="text-xs text-[#6c7088]">No required monthly expense is active, so no total is suggested.</p>
}

function ForecastReadout({
  issues,
  running,
  error,
  result,
  showTable,
  onToggleTable,
}: {
  issues: FieldIssue[]
  running: boolean
  error: string | null
  result: ForecastResponse | null
  showTable: boolean
  onToggleTable: () => void
}) {
  const blanks = issues.filter((issue) => issue.kind === "blank")
  const invalids = issues.filter((issue) => issue.kind === "invalid")
  return (
    <div className="mt-4">
      {blanks.length > 0 || invalids.length > 0 ? (
        <div className={`${cardClass} text-sm`} role="status">
          {blanks.length > 0 ? <p>Still needed: {blanks.map((issue) => issue.label).join(", ")}.</p> : null}
          {invalids.length > 0 ? (
            <ul className={`text-[#d9365a] ${blanks.length > 0 ? "mt-2" : ""}`}>
              {invalids.map((issue) => (
                <li key={issue.key}>{issue.message}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      {running && !result ? <p className="mt-3 text-sm text-[#6c7088]">Running the forecast…</p> : null}
      {error ? (
        <p className="mt-3 text-sm text-[#d9365a]" role="alert">
          {error}
        </p>
      ) : null}
      {result ? (
        <div className="mt-4">
          <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
            <Kpi
              label="Sales, likely"
              value={shortRupee(result.sales.likely)}
              detail={`low ${shortRupee(result.sales.low)} · high ${shortRupee(result.sales.high)}`}
              tone="accent"
            />
            <Kpi
              label="Profit, likely"
              value={shortRupee(result.profit.likely)}
              detail={`low ${shortRupee(result.profit.low)} · high ${shortRupee(result.profit.high)}`}
              tone={result.profit.likely < 0 ? "red" : "purple"}
            />
            <Kpi
              label="Lowest cash + bank"
              value={shortRupee(result.lowest_cash.likely)}
              detail={`likely · low ${shortRupee(result.lowest_cash.low)}`}
              tone={result.lowest_cash.low < 0 ? "red" : "slate"}
            />
            <Kpi
              label="Chance cash runs short"
              value={`${Math.round(result.shortfall_probability * 100)}%`}
              detail={horizonPhrase(result.months.length)}
              tone={result.shortfall_probability > 0.1 ? "red" : "amber"}
            />
          </div>
          {result.season_source === "flat" ? (
            <p className="mt-3 text-xs text-[#6c7088]">Season is flat because no sales history is available. Results are before GST.</p>
          ) : (
            <p className="mt-3 text-xs text-[#6c7088]">Results are before GST.</p>
          )}
          <section className={`mt-4 ${cardClass}`}>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <h3 className="text-[15px] font-semibold">
                {result.months.length === 1 ? "Cash flow, this month" : "Cash flow, month by month"}{" "}
                <span className="font-sans text-xs font-normal text-[#6c7088]">likely values</span>
              </h3>
              <button type="button" className="ml-auto rounded-[9px] border border-[#e6e8f1] bg-white px-3 py-1.5 text-[13px]" onClick={onToggleTable}>
                {showTable ? "Hide table" : "Show table"}
              </button>
            </div>
            <CashFlowChart months={result.months} />
          </section>
          {showTable ? <ForecastTable result={result} /> : null}
        </div>
      ) : null}
    </div>
  )
}

function ForecastTable({ result }: { result: ForecastResponse }) {
  return (
    <section className={`mt-3 ${cardClass}`}>
      <h3 className="text-[15px] font-semibold">
        Cash flow table <span className="font-sans text-xs font-normal text-[#6c7088]">likely in bold, low to high below</span>
      </h3>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="text-[#6c7088]">
            <tr>
              <th className="py-2 pr-3 font-medium">Month</th>
              <th className="py-2 pr-3 text-right font-medium">Sales</th>
              <th className="py-2 pr-3 text-right font-medium">Profit</th>
              <th className="py-2 pr-3 text-right font-medium">Money in</th>
              <th className="py-2 pr-3 text-right font-medium">Paid to suppliers</th>
              <th className="py-2 pr-3 text-right font-medium">Fixed expenses</th>
              <th className="py-2 text-right font-medium">Cash + bank at month end</th>
            </tr>
          </thead>
          <tbody>
            {result.months.map((month) => (
              <tr key={month.name} className="border-t border-[#e6e8f1] align-top">
                <td className="py-2 pr-3 font-semibold">{month.name}</td>
                <BandCell band={month.sales} />
                <BandCell band={month.profit} />
                <td className="py-2 pr-3 text-right tabular-nums">{shortRupee(month.money_in.likely)}</td>
                <td className="py-2 pr-3 text-right tabular-nums">{shortRupee(month.paid_to_suppliers.likely)}</td>
                <td className="py-2 pr-3 text-right tabular-nums">{shortRupee(month.fixed_expenses)}</td>
                <BandCell band={month.closing_cash} />
              </tr>
            ))}
            <tr className="border-t-2 border-[#e6e8f1]">
              <td className="py-2 pr-3 font-semibold">Total, likely</td>
              <td className="py-2 pr-3 text-right font-semibold tabular-nums">{shortRupee(result.totals.sales)}</td>
              <td className="py-2 pr-3 text-right font-semibold tabular-nums">{shortRupee(result.totals.profit)}</td>
              <td className="py-2 pr-3 text-right font-semibold tabular-nums">{shortRupee(result.totals.money_in)}</td>
              <td className="py-2 pr-3 text-right font-semibold tabular-nums">{shortRupee(result.totals.paid_to_suppliers)}</td>
              <td className="py-2 pr-3 text-right font-semibold tabular-nums">{shortRupee(result.totals.fixed_expenses)}</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-[#6c7088]">
        Money in: retail pays on the day; in the first month credit outstanding moves to the average you set. Paid to suppliers: what is
        owed today, then each month’s purchases after the days set. Each month’s low and high are separate, so they do not add up to the
        totals. Before GST.
      </p>
    </section>
  )
}

function BandCell({ band }: { band: { low: number; likely: number; high: number } }) {
  return (
    <td className={`py-2 pr-3 text-right tabular-nums ${band.likely < 0 ? "text-[#d9365a]" : ""}`}>
      <b>{shortRupee(band.likely)}</b>
      <div className={`text-xs ${band.low < 0 ? "text-[#d9365a]" : "text-[#6c7088]"}`}>
        {shortRupee(band.low)} to {shortRupee(band.high)}
      </div>
    </td>
  )
}

function Kpi({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: "accent" | "purple" | "red" | "slate" | "amber" }) {
  const color =
    tone === "red" ? "text-[#d9365a]" : tone === "purple" ? "text-[#8b4ccf]" : tone === "amber" ? "text-[#d48806]" : tone === "slate" ? "text-[#56607a]" : "text-[#2563eb]"
  return (
    <section className={cardClass}>
      <p className="text-sm text-[#6c7088]">{label}</p>
      <p className={`mt-1 font-display text-[23px] font-semibold tabular-nums ${color}`}>{value}</p>
      <p className="mt-1 text-xs text-[#6c7088]">{detail}</p>
    </section>
  )
}
