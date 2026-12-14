import { useEffect, useRef, useState } from "react"
import axios from "axios"
import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from "recharts"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchPipeline, updatePipelineAccount, updateWeeklyTarget } from "../../services/crm"
import type { PipelineAccount, PipelineList, PipelineStage } from "../../types/crm"
import { errorMessage } from "../../utils/errors"
import { shortDate, stageLabel } from "./labels"
import { AccountDialog, AddBusinessDialog } from "./PipelineDialogs"
import { PipelineBoard } from "./PipelineBoard"
import { matchesSearch, targetChange } from "./pipelineView"

const fieldClass = "rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm"
const primaryClass = "rounded-md bg-[#f26a1b] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"

export function PipelinePage() {
  useDocumentTitle("Pipeline")
  const [list, setList] = useState<PipelineList | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [search, setSearch] = useState("")
  const [notice, setNotice] = useState<{ tone: "good" | "bad"; text: string } | null>(null)
  const [creating, setCreating] = useState(false)
  const [openAccount, setOpenAccount] = useState<PipelineAccount | null>(null)
  const [targetDraft, setTargetDraft] = useState<string | null>(null)
  const savingTarget = useRef(false)
  if (targetDraft != null && list && targetDraft === String(list.weekly_call_target)) {
    setTargetDraft(null)
  }
  const targetText = targetDraft ?? (list ? String(list.weekly_call_target) : "")

  useEffect(() => {
    const controller = new AbortController()
    fetchPipeline(controller.signal)
      .then((next) => {
        if (!controller.signal.aborted) {
          setList(next)
          setLoadError(null)
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || axios.isCancel(error)) {
          return
        }
        setLoadError(errorMessage(error, "The pipeline could not be loaded."))
      })
    return () => controller.abort()
  }, [reloadKey])

  function refresh(message: string) {
    setNotice({ tone: "good", text: message })
    setCreating(false)
    setReloadKey((value) => value + 1)
  }

  async function onMove(account: PipelineAccount, stage: PipelineStage) {
    setNotice(null)
    try {
      await updatePipelineAccount(account.id, { stage })
      setNotice({ tone: "good", text: `${account.business_name} → ${stageLabel(stage)}` })
      setReloadKey((value) => value + 1)
    } catch (error) {
      setNotice({ tone: "bad", text: errorMessage(error, "The stage could not be changed.") })
      setReloadKey((value) => value + 1)
    }
  }

  async function commitTarget() {
    if (!list || savingTarget.current) {
      return
    }
    const next = targetChange(targetText, list.weekly_call_target)
    if (next == null) {
      setTargetDraft(null)
      return
    }
    savingTarget.current = true
    setNotice(null)
    try {
      await updateWeeklyTarget(next)
      setTargetDraft(String(next))
      setReloadKey((value) => value + 1)
    } catch (error) {
      setNotice({ tone: "bad", text: errorMessage(error, "The weekly target could not be saved.") })
      setTargetDraft(null)
    } finally {
      savingTarget.current = false
    }
  }

  const summary = list?.summary
  const visible = list ? list.items.filter((account) => matchesSearch(account, search)) : []
  const largest = list?.items.find((account) => account.id === summary?.largest_open_account_id) ?? null

  return (
    <div>
      {summary && list ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Kpi
            label="Calls this week"
            value={`${summary.calls_this_week} / ${list.weekly_call_target}`}
            detail={`${summary.target_met ? "target met" : `${summary.shortfall} short of target`} · last week ${summary.calls_last_week}`}
            tone={summary.target_met ? "accent" : "red"}
          />
          <Kpi
            label="Calls due"
            value={String(summary.due_today + summary.overdue)}
            detail={`${summary.due_today} today · ${summary.overdue} overdue`}
            tone={summary.overdue > 0 ? "red" : "slate"}
          />
          <Kpi
            label="Open pipeline"
            value={String(summary.open_tyres_per_year)}
            detail={countPhrase(summary.open_account_count, "account", "accounts")}
            tone="purple"
          />
          <Kpi
            label="Won accounts"
            value={String(summary.won_account_count)}
            detail="Won accounts bill later as Fleet customers."
            tone="amber"
          />
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <p className="max-w-xl text-sm text-[#6c7088]">
          Businesses we call: fleets, taxi operators, school buses, companies, car rentals, transporters. Drag a card or use ‹ ›.
        </p>
        <input
          className={`${fieldClass} min-w-48 flex-1`}
          value={search}
          placeholder="Search business, contact, or mobile"
          aria-label="Search businesses"
          onChange={(event) => setSearch(event.target.value)}
        />
        <label className="flex items-center gap-2 text-sm text-[#6c7088]" htmlFor="weekly-call-target">
          Weekly call target
          <input
            id="weekly-call-target"
            className={`${fieldClass} w-16`}
            inputMode="numeric"
            value={targetText}
            onChange={(event) => setTargetDraft(event.target.value)}
            onBlur={() => void commitTarget()}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault()
                void commitTarget()
                event.currentTarget.blur()
              }
            }}
          />
        </label>
        <button type="button" className={`ml-auto ${primaryClass}`} onClick={() => setCreating(true)}>
          + Business
        </button>
      </div>

      {notice ? (
        <p className={`mt-3 text-sm ${notice.tone === "bad" ? "text-[#d9365a]" : "text-[#23253a]"}`} role="status">
          {notice.text}
        </p>
      ) : null}

      {loadError ? (
        <div className="mt-4 rounded-[14px] bg-white p-5">
          <p className="text-sm text-[#d9365a]">{loadError}</p>
          <button type="button" className={`mt-3 ${primaryClass}`} onClick={() => setReloadKey((value) => value + 1)}>
            Try again
          </button>
        </div>
      ) : null}

      {!list && !loadError ? <p className="mt-4 text-sm text-[#6c7088]">Loading CRM…</p> : null}

      {list && summary ? (
        <>
          <div className="mt-4">
            <PipelineBoard
              items={visible}
              onOpen={setOpenAccount}
              onMove={(account, stage) => void onMove(account, stage)}
            />
          </div>
          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
              <h3 className="font-semibold">
                Calls each week <span className="font-normal text-[#6c7088]">target {list.weekly_call_target} a week</span>
              </h3>
              <div className="mt-3 h-[170px]">
                <ResponsiveContainer width="100%" height={170}>
                  <BarChart data={summary.weeks.map((week) => ({ week: shortDate(week.start), calls: week.calls }))}>
                    <XAxis dataKey="week" tick={{ fill: "#6c7088", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis allowDecimals={false} width={28} tick={{ fill: "#6c7088", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <Bar dataKey="calls" fill="#f26a1b" maxBarSize={28} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
              <h3 className="font-semibold">Pipeline snapshot</h3>
              <dl className="mt-3 grid gap-3 text-sm">
                <Snapshot
                  label="Calls this week"
                  value={`${summary.calls_this_week} calls this week against a target of ${list.weekly_call_target}; ${summary.calls_last_week} last week.`}
                />
                <Snapshot
                  label="Calls due"
                  value={`${countPhrase(summary.due_today, "account", "accounts")} due today and ${summary.overdue} overdue.`}
                />
                <Snapshot
                  label="Stuck"
                  value={
                    summary.stuck_stage && summary.stuck_count > 0
                      ? `${stageLabel(summary.stuck_stage)}: ${countPhrase(summary.stuck_count, "account", "accounts")} with a missed call date.`
                      : "No stage has missed calls."
                  }
                />
                <Snapshot
                  label="Biggest open account"
                  value={
                    largest
                      ? `${largest.business_name}: ${largest.tyres_per_year} tyres a year. Now at ${stageLabel(largest.stage)}.`
                      : "No open accounts."
                  }
                />
                <Snapshot
                  label="Won accounts"
                  value={`${countPhrase(summary.won_account_count, "account", "accounts")}. They bill as Fleet customers with their own price and credit days.`}
                />
              </dl>
            </section>
          </div>
        </>
      ) : null}

      {creating ? (
        <AddBusinessDialog
          onClose={() => setCreating(false)}
          onSaved={() => refresh("Business added · first call today")}
        />
      ) : null}
      {openAccount ? (
        <AccountDialog
          account={openAccount}
          onClose={() => setOpenAccount(null)}
          onUpdated={(account, message) => {
            setOpenAccount(account)
            refresh(message)
          }}
        />
      ) : null}
    </div>
  )
}

function countPhrase(count: number, singular: string, plural: string) {
  return `${count} ${count === 1 ? singular : plural}`
}

function Kpi({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: string }) {
  const accent =
    tone === "red"
      ? "text-[#d9365a]"
      : tone === "purple"
        ? "text-[#8b4ccf]"
        : tone === "amber"
          ? "text-[#d48806]"
          : tone === "slate"
            ? "text-[#56607a]"
            : "text-[#f26a1b]"
  return (
    <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
      <p className="text-sm text-[#6c7088]">{label}</p>
      <p className={`mt-1 text-3xl font-semibold ${accent}`}>{value}</p>
      <p className="mt-1 text-sm text-[#6c7088]">{detail}</p>
    </section>
  )
}

function Snapshot({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[#6c7088]">{label}</dt>
      <dd className="mt-0.5">{value}</dd>
    </div>
  )
}
