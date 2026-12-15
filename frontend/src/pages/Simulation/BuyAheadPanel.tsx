import { useEffect, useState } from "react"
import axios from "axios"
import { runBuyAhead } from "../../services/buyAhead"
import type { BuyAheadRequest, BuyAheadResponse } from "../../types/buyAhead"
import { errorMessage } from "../../utils/errors"
import { shortRupee } from "./forecastForm"
import {
  buyAheadIssues,
  buyAheadPayload,
  emptyBuyAheadDraft,
  emptySizeRow,
  formatWorkshopDate,
  orderMessage,
  seedMoney,
  stockTextForResponse,
  visibleSizes,
  workshopToday,
  type BuyAheadDraft,
  type BuyIssue,
  type SizeDraft,
} from "./buyAheadForm"

const cardClass =
  "rounded-[14px] border border-[#e6e8f1] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)] sm:p-[18px]"
const inputClass =
  "w-full rounded-lg border border-[#e6e8f1] bg-white px-2.5 py-1.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f26a1b]"

export function BuyAheadPanel({
  seedCash,
  seedBank,
  active,
}: {
  seedCash: string
  seedBank: string
  active: boolean
}) {
  const [draft, setDraft] = useState<BuyAheadDraft>(emptyBuyAheadDraft)
  const [cashTouched, setCashTouched] = useState(false)
  const [bankTouched, setBankTouched] = useState(false)
  const [chosenWeek, setChosenWeek] = useState<number | null>(null)
  const [result, setResult] = useState<{ key: string; response: BuyAheadResponse } | null>(null)
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null)
  const [orderOpen, setOrderOpen] = useState(false)

  const cashShown = !cashTouched && draft.cash_in_hand === "" ? (seedMoney(seedCash) ?? "") : draft.cash_in_hand
  const bankShown = !bankTouched && draft.bank_balance === "" ? (seedMoney(seedBank) ?? "") : draft.bank_balance
  const viewDraft = { ...draft, cash_in_hand: cashShown, bank_balance: bankShown }
  const today = workshopToday()
  const issues = buyAheadIssues(viewDraft, today)
  const payload = buyAheadPayload(viewDraft, chosenWeek, today)
  const requestKey = payload ? JSON.stringify(payload) : ""
  const response = result?.key === requestKey ? result.response : null
  const runError = failure?.key === requestKey ? failure.message : null

  useEffect(() => {
    if (requestKey === "") {
      return
    }
    const controller = new AbortController()
    const body = JSON.parse(requestKey) as BuyAheadRequest
    runBuyAhead(body, controller.signal)
      .then((next) => {
        if (!controller.signal.aborted) {
          setResult({ key: requestKey, response: next })
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || axios.isCancel(error)) {
          return
        }
        setFailure({ key: requestKey, message: errorMessage(error, "The price change could not be calculated.") })
      })
    return () => controller.abort()
  }, [requestKey])

  function edit(next: BuyAheadDraft) {
    setChosenWeek(null)
    setOrderOpen(false)
    setDraft(next)
  }

  const copyText = response ? orderMessage(response) : null
  const shownWeek = chosenWeek ?? response?.week ?? 0
  if (!active) {
    return null
  }

  return (
    <div className="mt-4">
      <section className={cardClass}>
        <h3 className="font-display text-[15px] font-semibold">
          Price change: buy ahead?{" "}
          <small className="font-sans text-xs font-normal text-[#6c7088]">
            buy ahead only while the price saving beats the cost of holding stock
          </small>
        </h3>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Brand" value={draft.brand} onChange={(value) => edit({ ...draft, brand: value })} />
          <Field
            label="Price change (%)"
            value={draft.price_change_percent}
            onChange={(value) => edit({ ...draft, price_change_percent: value })}
          />
          <Field
            label="From"
            type="date"
            value={draft.effective_on}
            onChange={(value) => edit({ ...draft, effective_on: value })}
          />
          <Field
            label="Holding cost a month (%)"
            value={draft.holding_cost_percent}
            onChange={(value) => edit({ ...draft, holding_cost_percent: value })}
          />
        </div>
        <p className="mt-3 text-xs text-[#6c7088]">
          Holding cost is interest on the money tied up plus storage and tyre ageing. Selling pace is the last 90 days;
          only sizes that sell at least three in that time are included.
        </p>
        <p className="mt-2 text-xs text-[#6c7088]">Nothing here reads a catalogue or places an order.</p>
      </section>

      <section className={`mt-4 ${cardClass}`}>
        <h3 className="font-display text-[15px] font-semibold">Money</h3>
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Field
            label="Cash in hand (₹)"
            value={cashShown}
            onChange={(value) => {
              setCashTouched(true)
              edit({ ...draft, cash_in_hand: value })
            }}
          />
          <Field
            label="Bank balance (₹)"
            value={bankShown}
            onChange={(value) => {
              setBankTouched(true)
              edit({ ...draft, bank_balance: value })
            }}
          />
        </div>
        <p className="mt-3 text-xs text-[#6c7088]">
          Type today’s cash and bank balance. A figure entered on Month by month is shown here until you change it.
          Neither figure is assumed.
        </p>
      </section>

      <section className={`mt-4 ${cardClass}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-[15px] font-semibold">Sizes</h3>
          <button
            type="button"
            className="rounded-[9px] border border-[#e6e8f1] bg-white px-3 py-1.5 text-[13px]"
            onClick={() => edit({ ...draft, sizes: [...draft.sizes, emptySizeRow()] })}
          >
            Add a size
          </button>
        </div>
        {draft.sizes.length === 0 ? (
          <p className="mt-3 text-sm text-[#6c7088]">Add each size you want to test. Leave this empty and the page will say an order cannot be calculated.</p>
        ) : (
          <div className="mt-3 grid gap-3">
            {draft.sizes.map((row, index) => (
              <SizeRow
                key={row.id}
                index={index}
                row={row}
                onChange={(next) => edit({ ...draft, sizes: draft.sizes.map((item) => (item.id === row.id ? next : item)) })}
                onRemove={() => edit({ ...draft, sizes: draft.sizes.filter((item) => item.id !== row.id) })}
              />
            ))}
          </div>
        )}
      </section>

      <BuyAheadReadout
        issues={issues}
        running={requestKey !== "" && response == null && runError == null}
        error={runError}
        result={response}
        draft={viewDraft}
        shownWeek={shownWeek}
        onWeek={(week) => {
          setOrderOpen(false)
          setChosenWeek(week)
        }}
        orderOpen={orderOpen}
        copyText={copyText}
        onOpenOrder={() => setOrderOpen(true)}
        onCloseOrder={() => setOrderOpen(false)}
      />
    </div>
  )
}

function Field({
  label,
  value,
  onChange,
  type = "text",
}: {
  label: string
  value: string
  onChange: (value: string) => void
  type?: "text" | "date"
}) {
  return (
    <label className="block text-xs text-[#6c7088]">
      {label}
      <input className={`mt-1 ${inputClass} text-[#23253a]`} type={type} value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  )
}

function SizeRow({
  index,
  row,
  onChange,
  onRemove,
}: {
  index: number
  row: SizeDraft
  onChange: (row: SizeDraft) => void
  onRemove: () => void
}) {
  const number = index + 1
  return (
    <div className="grid grid-cols-1 gap-2 rounded-xl border border-[#e6e8f1] p-3 sm:grid-cols-2 lg:grid-cols-6">
      <Field label={`Size ${number}`} value={row.size} onChange={(size) => onChange({ ...row, size })} />
      <Field label={`Pattern ${number}`} value={row.pattern} onChange={(pattern) => onChange({ ...row, pattern })} />
      <Field label={`Sold in 90 days ${number}`} value={row.sold_90} onChange={(sold_90) => onChange({ ...row, sold_90 })} />
      <Field label={`Stock now ${number}`} value={row.stock} onChange={(stock) => onChange({ ...row, stock })} />
      <Field
        label={`Purchase cost ex-GST ${number}`}
        value={row.purchase_cost}
        onChange={(purchase_cost) => onChange({ ...row, purchase_cost })}
      />
      <div className="flex items-end">
        <button type="button" className="rounded-[9px] border border-[#e6e8f1] px-3 py-1.5 text-[13px]" onClick={onRemove}>
          Remove size {number}
        </button>
      </div>
    </div>
  )
}

function BuyAheadReadout({
  issues,
  running,
  error,
  result,
  draft,
  shownWeek,
  onWeek,
  orderOpen,
  copyText,
  onOpenOrder,
  onCloseOrder,
}: {
  issues: BuyIssue[]
  running: boolean
  error: string | null
  result: BuyAheadResponse | null
  draft: BuyAheadDraft
  shownWeek: number
  onWeek: (week: number) => void
  orderOpen: boolean
  copyText: string | null
  onOpenOrder: () => void
  onCloseOrder: () => void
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
      {running && !result ? <p className="mt-3 text-sm text-[#6c7088]">Checking the price change…</p> : null}
      {error ? (
        <p className="mt-3 text-sm text-[#d9365a]" role="alert">
          {error}
        </p>
      ) : null}
      {result ? (
        <ResultView
          result={result}
          draft={draft}
          shownWeek={shownWeek}
          onWeek={onWeek}
          orderOpen={orderOpen}
          copyText={copyText}
          onOpenOrder={onOpenOrder}
          onCloseOrder={onCloseOrder}
        />
      ) : null}
    </div>
  )
}

function ResultView({
  result,
  draft,
  shownWeek,
  onWeek,
  orderOpen,
  copyText,
  onOpenOrder,
  onCloseOrder,
}: {
  result: BuyAheadResponse
  draft: BuyAheadDraft
  shownWeek: number
  onWeek: (week: number) => void
  orderOpen: boolean
  copyText: string | null
  onOpenOrder: () => void
  onCloseOrder: () => void
}) {
  if (result.message) {
    return (
      <section className={`mt-4 ${cardClass}`}>
        <p>{result.message}</p>
      </section>
    )
  }
  if (result.price_change_percent === 0 && result.quantity != null) {
    return (
      <section className="mt-4 rounded-[14px] border-[1.5px] border-[#f26a1b] bg-[#ffeadd] p-4">
        <p className="font-display text-lg font-semibold">No price change.</p>
        <p className="mt-2 text-sm">The price stays the same on {formatWorkshopDate(result.effective_on)}. There is no extra buy and no credit to ask for.</p>
      </section>
    )
  }
  if (result.sizes.length === 0) {
    return (
      <section className={`mt-4 ${cardClass}`}>
        <p>
          {result.excluded_count > 0
            ? "None of these sizes sold 3 or more in the last 90 days, so there is no recommendation."
            : "An order quantity cannot be calculated."}
        </p>
      </section>
    )
  }

  const rise = result.price_change_percent > 0
  const date = formatWorkshopDate(result.effective_on)
  const rows = visibleSizes(result)
  const stocks = stockTextForResponse(draft, result)
  const stockBySize = new Map(result.sizes.map((size, index) => [size, stocks[index] ?? ""]))
  return (
    <div className="mt-4">
      {result.excluded_count > 0 ? (
        <p className="mb-3 text-sm text-[#6c7088]">
          {result.excluded_count === 1
            ? "1 size was left out because it sold fewer than 3 in the last 90 days."
            : `${result.excluded_count} sizes were left out because they sold fewer than 3 in the last 90 days.`}
        </p>
      ) : null}
      <Summary result={result} date={date} />
      {rise && result.weekly_net_savings ? (
        <WeekChart
          nets={result.weekly_net_savings}
          shownWeek={shownWeek}
          recommended={result.recommended_week ?? 0}
          date={date}
          onWeek={onWeek}
        />
      ) : null}
      {rise ? <RiseFigures result={result} date={date} /> : <FallFigures result={result} date={date} />}
      <SizeTable result={result} rows={rows} stockBySize={stockBySize} date={date} copyText={copyText} onOpenOrder={onOpenOrder} />
      {orderOpen && copyText ? <OrderDialog text={copyText} onClose={onCloseOrder} /> : null}
    </div>
  )
}

function Summary({ result, date }: { result: BuyAheadResponse; date: string }) {
  const cashLow = (result.cash_left ?? 0) < 100000
  if (result.price_change_percent > 0 && (result.quantity ?? 0) === 0) {
    return (
      <section className="rounded-[14px] border-[1.5px] border-[#f26a1b] bg-[#ffeadd] p-4">
        <p className="font-display text-lg font-semibold">No extra {result.brand} buying needed</p>
        <p className="mt-2 text-sm">Your stock already covers the weeks after {date}. Keep buying as usual.</p>
      </section>
    )
  }
  if (result.price_change_percent > 0) {
    const bought = result.sizes.filter((size) => size.quantity > 0)
    const listed = bought.slice(0, 5).map((size) => `${size.size} × ${size.quantity}`).join(" · ")
    const more = bought.length > 5 ? ` and ${bought.length - 5} more sizes` : ""
    return (
      <section className="rounded-[14px] border-[1.5px] border-[#f26a1b] bg-[#ffeadd] p-4">
        <p className="font-display text-lg font-semibold">
          Buy {result.quantity} extra {result.brand} tyres in the week before {date}.
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-7">
          <li>
            <b>What:</b> {listed}
            {more}
          </li>
          <li>
            <b>Why:</b> the price rises {result.price_change_percent}% on {date}. This stock covers about {result.week} weeks
            of sales after that at the old price.
          </li>
          <li>
            <b>Money:</b> {shortRupee(result.money_needed ?? 0)} with GST · saves {shortRupee(result.saving ?? 0)}, or{" "}
            {shortRupee(result.net_saving ?? 0)} after holding cost ·{" "}
            {cashLow ? (
              <span className="text-[#d9365a]">
                leaves only {shortRupee(result.cash_left ?? 0)} in cash and bank: buy fewer weeks
              </span>
            ) : (
              <span>leaves {shortRupee(result.cash_left ?? 0)} in cash and bank</span>
            )}
          </li>
          <li>
            <b>Until then:</b> keep buying as usual. Normal orders are not included here.
          </li>
        </ul>
      </section>
    )
  }
  const drop = Math.abs(result.price_change_percent)
  const expected = result.sizes.reduce((sum, size) => sum + Math.round(size.expected_stock), 0)
  return (
    <section className="rounded-[14px] border-[1.5px] border-[#f26a1b] bg-[#ffeadd] p-4">
      <p className="font-display text-lg font-semibold">
        Don’t buy ahead: {result.brand} gets {drop}% cheaper on {date}.
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-7">
        <li>Buy only what sells before {date}; keep stock low until then.</li>
        {result.credit_claimable ? (
          <li>
            About {expected} tyres will still be in stock on that date. Ask {result.brand} for a price-drop credit of about{" "}
            {shortRupee(result.credit ?? 0)}.
          </li>
        ) : (
          <li>Your stock sells before then, so there’s nothing to claim.</li>
        )}
      </ul>
    </section>
  )
}

function WeekChart({
  nets,
  shownWeek,
  recommended,
  date,
  onWeek,
}: {
  nets: number[]
  shownWeek: number
  recommended: number
  date: string
  onWeek: (week: number) => void
}) {
  const max = Math.max(...nets.map((value) => Math.abs(value)), 1)
  return (
    <section className={`mt-4 ${cardClass}`}>
      <label className="block text-sm">
        Buy ahead for <b>{shownWeek} week{shownWeek === 1 ? "" : "s"}</b> after {date}
        <input
          className="mt-2 w-full accent-[#f26a1b]"
          type="range"
          min={0}
          max={13}
          step={1}
          value={shownWeek}
          aria-label="Weeks to buy ahead"
          onChange={(event) => onWeek(Number(event.target.value))}
        />
      </label>
      <div className="mt-3 flex h-[84px] items-end gap-1.5" role="group" aria-label="Net saving by week">
        {nets.map((value, index) => {
          const height = Math.max(2, Math.round((Math.max(0, value) / max) * 60))
          const selected = index === shownWeek
          const best = index === recommended && !selected
          return (
            <button
              key={index}
              type="button"
              aria-label={`Week ${index}`}
              aria-pressed={selected}
              className="flex h-full min-w-0 flex-1 flex-col items-center justify-end"
              onClick={() => onWeek(index)}
            >
              <span
                className={`block w-full rounded-t ${selected ? "bg-[#f26a1b]" : best ? "bg-[#ff8f3f]" : "bg-[#e9ecf3]"}`}
                style={{ height }}
              />
              <span className="mt-0.5 text-[11px] text-[#6c7088]">{index}</span>
            </button>
          )
        })}
      </div>
      <p className="mt-2 text-xs text-[#6c7088]">
        Normal buying carries on until {date}; this is only the extra stock bought in the last week before it. Net saving by
        weeks bought ahead. <b>Best: {recommended} weeks</b>
        {shownWeek !== recommended ? `. This view is week ${shownWeek}.` : "."} Beyond that, holding the stock costs more
        than the price rise saves, or cash and bank would drop below ₹1 L.
      </p>
    </section>
  )
}

function RiseFigures({ result, date }: { result: BuyAheadResponse; date: string }) {
  const cashLow = (result.cash_left ?? 0) < 100000
  return (
    <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
      <Kpi label="Extra tyres to buy" value={String(result.quantity ?? 0)} detail={`in the week before ${date}`} tone="accent" />
      <Kpi label="Money needed" value={shortRupee(result.money_needed ?? 0)} detail="with GST" tone="purple" />
      <Kpi label="Saving" value={shortRupee(result.saving ?? 0)} detail="vs buying after the rise" tone="accent" />
      <Kpi
        label="Net saving"
        value={shortRupee(result.net_saving ?? 0)}
        detail={`after ${shortRupee(result.holding_cost ?? 0)} holding cost`}
        tone={(result.net_saving ?? 0) > 0 ? "accent" : "red"}
      />
      <Kpi
        label="Cash left"
        value={shortRupee(result.cash_left ?? 0)}
        detail={cashLow ? "too low: buy fewer weeks" : "cash and bank after buying"}
        tone={cashLow ? "red" : "slate"}
      />
    </div>
  )
}

function FallFigures({ result, date }: { result: BuyAheadResponse; date: string }) {
  const expected = result.sizes.reduce((sum, size) => sum + Math.round(size.expected_stock), 0)
  const claimable = result.credit_claimable === true
  return (
    <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
      <Kpi label={`Expected stock on ${date}`} value={String(expected)} detail="buy only what sells before the drop" tone="accent" />
      <Kpi
        label="Ask the brand for"
        value={claimable ? shortRupee(result.credit ?? 0) : "—"}
        detail={
          claimable
            ? `credit on stock still in hand on ${date}`
            : `nothing to claim. Calculated credit ${shortRupee(result.credit ?? 0)}.`
        }
        tone="purple"
      />
    </div>
  )
}

function SizeTable({
  result,
  rows,
  stockBySize,
  date,
  copyText,
  onOpenOrder,
}: {
  result: BuyAheadResponse
  rows: BuyAheadResponse["sizes"]
  stockBySize: Map<BuyAheadResponse["sizes"][number], string>
  date: string
  copyText: string | null
  onOpenOrder: () => void
}) {
  const rise = result.price_change_percent > 0
  return (
    <section className={`mt-4 ${cardClass}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-display text-[15px] font-semibold">
          Size by size{" "}
          <small className="font-sans text-xs font-normal text-[#6c7088]">
            {rows.length} sizes · {result.brand}
          </small>
        </h3>
        {copyText ? (
          <button type="button" className="rounded-[9px] bg-[#f26a1b] px-3 py-1.5 text-[13px] font-semibold text-white" onClick={onOpenOrder}>
            Make order
          </button>
        ) : null}
      </div>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="text-xs text-[#6c7088]">
            <tr>
              <th className="py-2 pr-3 font-medium">Size</th>
              <th className="py-2 pr-3 text-right font-medium">Run rate a month</th>
              <th className="py-2 pr-3 text-right font-medium">Stock now</th>
              <th className="py-2 pr-3 text-right font-medium">Weeks of stock now</th>
              <th className="py-2 pr-3 text-right font-medium">Expected stock on {date}</th>
              {rise ? <th className="py-2 pr-3 text-right font-medium">Buy extra</th> : null}
              {rise ? <th className="py-2 pr-3 text-right font-medium">Weeks covered after {date}</th> : null}
              <th className="py-2 text-right font-medium">{rise ? "Saving" : "Credit to claim"}</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td className="py-3 text-[#6c7088]" colSpan={rise ? 8 : 6}>
                  {rise ? "Stock in hand already covers this. Nothing extra to buy." : "Nothing in this list has a credit to claim."}
                </td>
              </tr>
            ) : (
              rows.map((size) => (
                <tr key={`${size.size}-${size.pattern}`} className="border-t border-[#e6e8f1]">
                  <td className="py-2 pr-3">
                    <b>{size.size}</b> {size.pattern ? <span className="text-[#6c7088]">{size.pattern}</span> : null}
                  </td>
                  <td className="py-2 pr-3 text-right tabular-nums">{Math.round(size.monthly_pace)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{stockBySize.get(size) || "—"}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{size.weeks_stock_now}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{Math.round(size.expected_stock)}</td>
                  {rise ? <td className="py-2 pr-3 text-right font-semibold tabular-nums">{size.quantity}</td> : null}
                  {rise ? <td className="py-2 pr-3 text-right tabular-nums">{size.weeks_covered_after}</td> : null}
                  <td className="py-2 text-right tabular-nums">{shortRupee(rise ? size.saving : size.credit)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function OrderDialog({ text, onClose }: { text: string; onClose: () => void }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-[#050506]/40 p-4" role="presentation">
      <div className={`${cardClass} max-w-lg`} role="dialog" aria-modal="true" aria-label="Order to copy">
        <h3 className="font-display text-[15px] font-semibold">Order to copy</h3>
        <p className="mt-1 text-xs text-[#6c7088]">This copies a message only. It does not create a purchase or change stock.</p>
        <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-[#f4f5fa] p-3 text-sm">{text}</pre>
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            className="rounded-[9px] bg-[#f26a1b] px-3 py-1.5 text-[13px] font-semibold text-white"
            onClick={() => {
              void navigator.clipboard.writeText(text).then(() => setCopied(true))
            }}
          >
            Copy order to send
          </button>
          <button type="button" className="rounded-[9px] border border-[#e6e8f1] px-3 py-1.5 text-[13px]" onClick={onClose}>
            Close
          </button>
        </div>
        {copied ? <p className="mt-2 text-xs text-[#6c7088]">Copied.</p> : null}
      </div>
    </div>
  )
}

function Kpi({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: "accent" | "purple" | "red" | "slate" }) {
  const color = tone === "accent" ? "text-[#f26a1b]" : tone === "purple" ? "text-[#8b4ccf]" : tone === "red" ? "text-[#d9365a]" : "text-[#56607a]"
  return (
    <section className={cardClass}>
      <p className="text-xs text-[#6c7088]">{label}</p>
      <p className={`mt-1 font-display text-[23px] font-semibold tabular-nums ${color}`}>{value}</p>
      <p className="mt-1 text-xs text-[#6c7088]">{detail}</p>
    </section>
  )
}
