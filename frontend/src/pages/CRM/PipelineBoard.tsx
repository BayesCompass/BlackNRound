import { useRef, useState, type DragEvent } from "react"
import type { PipelineAccount, PipelineStage } from "../../types/crm"
import { businessTypeLabel, pillClass, pipelineOutcomeLabel, pipelineStages, shortDate, stageBorder } from "./labels"
import { arrowTarget, columnAccounts, columnLimit, dueState, workshopToday } from "./pipelineView"

export function PipelineBoard({
  items,
  onOpen,
  onMove,
}: {
  items: PipelineAccount[]
  onOpen: (account: PipelineAccount) => void
  onMove: (account: PipelineAccount, stage: PipelineStage) => void
}) {
  const today = workshopToday()
  const dragging = useRef<number | null>(null)
  const [over, setOver] = useState<PipelineStage | null>(null)
  const [expanded, setExpanded] = useState<Partial<Record<PipelineStage, boolean>>>({})

  function dropOn(stage: PipelineStage) {
    const id = dragging.current
    dragging.current = null
    setOver(null)
    if (id == null) {
      return
    }
    const account = items.find((item) => item.id === id)
    if (!account || account.stage === stage) {
      return
    }
    onMove(account, stage)
  }

  return (
    <div className="grid grid-cols-[repeat(5,minmax(210px,1fr))] gap-3 overflow-x-auto pb-1">
      {pipelineStages.map((column) => {
        const accounts = columnAccounts(items, column.code, today)
        const open = expanded[column.code] === true
        const visible = open ? accounts : accounts.slice(0, columnLimit)
        const hidden = accounts.length - visible.length
        return (
          <section
            key={column.code}
            aria-label={column.label}
            className={`grid content-start gap-2.5 rounded-[14px] p-2.5 ${
              column.code === "lost" ? "border border-dashed border-[#e6e8f1] bg-transparent" : "border border-[#e6e8f1] bg-[#f4f5fa]"
            } ${over === column.code ? "border-[#f26a1b] bg-[#fff4ec]" : ""}`}
            onDragOver={(event) => {
              event.preventDefault()
              if (over !== column.code) {
                setOver(column.code)
              }
            }}
            onDrop={(event) => {
              event.preventDefault()
              dropOn(column.code)
            }}
          >
            <header className="flex items-center gap-2 border-b-[3px] px-1 pb-2" style={{ borderColor: stageBorder(column.code) }}>
              <h3 className="text-sm font-semibold">{column.label}</h3>
              <span className="rounded-full border border-[#e6e8f1] bg-white px-2 text-xs">{accounts.length}</span>
            </header>
            {visible.map((account) => (
              <AccountCard
                key={account.id}
                account={account}
                today={today}
                onOpen={onOpen}
                onMove={onMove}
                onDragStart={(id) => {
                  dragging.current = id
                }}
                onDragEnd={() => {
                  dragging.current = null
                  setOver(null)
                }}
              />
            ))}
            {hidden > 0 ? (
              <button
                type="button"
                className="justify-self-center text-sm text-[#6c7088] underline"
                onClick={() => setExpanded((current) => ({ ...current, [column.code]: true }))}
              >
                + {hidden} more
              </button>
            ) : null}
            {open && accounts.length > columnLimit ? (
              <button
                type="button"
                className="justify-self-center text-sm text-[#6c7088] underline"
                onClick={() => setExpanded((current) => ({ ...current, [column.code]: false }))}
              >
                Show fewer
              </button>
            ) : null}
            {accounts.length === 0 ? (
              <p className="rounded-[10px] border border-dashed border-[#e6e8f1] px-3 py-4 text-center text-xs text-[#6c7088]">
                Drop a card here
              </p>
            ) : null}
          </section>
        )
      })}
    </div>
  )
}

function AccountCard({
  account,
  today,
  onOpen,
  onMove,
  onDragStart,
  onDragEnd,
}: {
  account: PipelineAccount
  today: string
  onOpen: (account: PipelineAccount) => void
  onMove: (account: PipelineAccount, stage: PipelineStage) => void
  onDragStart: (id: number) => void
  onDragEnd: () => void
}) {
  const due = dueState(account, today)
  const latest = account.last_call ?? account.calls[account.calls.length - 1] ?? null
  const back = arrowTarget(account.stage, "back")
  const forward = arrowTarget(account.stage, "forward")

  function startDrag(event: DragEvent<HTMLElement>) {
    const target = event.target
    if (target instanceof Element && target.closest("button")) {
      event.preventDefault()
      return
    }
    if (event.dataTransfer) {
      event.dataTransfer.setData("text/plain", String(account.id))
      event.dataTransfer.effectAllowed = "move"
    }
    onDragStart(account.id)
  }

  return (
    <article
      aria-label={account.business_name}
      draggable
      onDragStart={startDrag}
      onDragEnd={onDragEnd}
      className={`grid cursor-grab gap-1 rounded-xl border bg-white p-3 text-[13px] shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)] active:cursor-grabbing ${
        due?.kind === "overdue" ? "border-[#d9365a] shadow-[inset_3px_0_0_#d9365a,0_6px_20px_rgba(22,26,52,0.05)]" : "border-[#e6e8f1]"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <h4 className="font-semibold leading-tight">{account.business_name}</h4>
        <span className={pillClass("slate")}>{businessTypeLabel(account.business_type)}</span>
      </div>
      <p className="text-[#6c7088]">
        {account.contact_name ?? "—"} · {account.vehicle_count} vehicles
      </p>
      <p>{account.tyres_per_year} tyres a year</p>
      <p className="text-[#6c7088]">Buys from: {account.current_supplier}</p>
      {latest ? (
        <p className="border-t border-dashed border-[#e6e8f1] pt-1 text-xs text-[#6c7088]">
          {shortDate(latest.call_date)} · {pipelineOutcomeLabel(latest.outcome)}
          {latest.note ? <span className="block truncate">{latest.note}</span> : null}
        </p>
      ) : (
        <p className="border-t border-dashed border-[#e6e8f1] pt-1 text-xs text-[#6c7088]">Not called yet</p>
      )}
      <div className="flex items-center gap-1 pt-1">
        {due?.kind === "overdue" ? <span className="text-xs font-medium text-[#d9365a]">Due {shortDate(due.date)}</span> : null}
        {due?.kind === "today" ? <span className="text-xs font-semibold text-[#d48806]">Call today</span> : null}
        {due?.kind === "later" ? <span className="text-xs text-[#6c7088]">Call {shortDate(due.date)}</span> : null}
        <span className="ml-auto flex gap-1">
          {back ? (
            <button
              type="button"
              className="rounded-md bg-white px-2 py-0.5 text-sm ring-1 ring-[#e6e8f1]"
              aria-label="Move back"
              onClick={() => onMove(account, back)}
            >
              ‹
            </button>
          ) : null}
          {forward ? (
            <button
              type="button"
              className="rounded-md bg-white px-2 py-0.5 text-sm ring-1 ring-[#e6e8f1]"
              aria-label="Move forward"
              onClick={() => onMove(account, forward)}
            >
              ›
            </button>
          ) : null}
          <button
            type="button"
            className="rounded-md bg-white px-2 py-0.5 text-sm ring-1 ring-[#e6e8f1]"
            onClick={() => onOpen(account)}
          >
            Open
          </button>
        </span>
      </div>
    </article>
  )
}
