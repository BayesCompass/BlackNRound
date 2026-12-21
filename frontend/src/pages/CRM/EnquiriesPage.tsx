import { useEffect, useState } from "react"
import axios from "axios"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchEnquiries, markCalled } from "../../services/crm"
import type { CalledFilter, Enquiry, EnquiryList } from "../../types/crm"
import { errorMessage } from "../../utils/errors"
import { FollowUpDialog, NewEnquiryDialog } from "./EnquiryDialogs"
import { pillClass, shortDate, sourceByCode, sourceLabel, sources } from "./labels"

const calledFilters: { code: CalledFilter; label: string }[] = [
  { code: "not", label: "Not called" },
  { code: "called", label: "Called" },
  { code: "all", label: "All" },
]

const fieldClass = "rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm"
const primaryClass = "rounded-md bg-[#f26a1b] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"

export function EnquiriesPage() {
  useDocumentTitle("Enquiries")
  const [called, setCalled] = useState<CalledFilter>("not")
  const [source, setSource] = useState("")
  const [search, setSearch] = useState("")
  const [reloadKey, setReloadKey] = useState(0)
  const [list, setList] = useState<EnquiryList | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [showAll, setShowAll] = useState(false)
  const [notice, setNotice] = useState<{ tone: "good" | "bad"; text: string } | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [creating, setCreating] = useState(false)
  const [followUp, setFollowUp] = useState<Enquiry | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const query = search.trim()
    fetchEnquiries(
      {
        called,
        ...(source ? { source } : {}),
        ...(query ? { q: query } : {}),
      },
      controller.signal,
    )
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
        if (!controller.signal.aborted) {
          setLoadError(errorMessage(error, "The enquiry list could not be loaded."))
        }
      })
    return () => controller.abort()
  }, [called, source, search, reloadKey])

  function refresh(message: string) {
    setNotice({ tone: "good", text: message })
    setCreating(false)
    setFollowUp(null)
    setReloadKey((value) => value + 1)
  }

  async function onMarkCalled(enquiry: Enquiry) {
    setBusyId(enquiry.id)
    setNotice(null)
    try {
      await markCalled(enquiry.id)
      refresh(`Marked called · ${enquiry.customer_name}`)
    } catch (error) {
      setNotice({ tone: "bad", text: errorMessage(error, "The call could not be saved.") })
    } finally {
      setBusyId(null)
    }
  }

  const summary = list?.summary
  const visible = list ? (showAll ? list.items : list.items.slice(0, 15)) : []

  return (
    <div>
      {summary ? (
        <div className="grid gap-3 sm:grid-cols-3">
          <Kpi label="Enquiries" value={String(summary.enquiry_count)} detail="this month" tone="accent" />
          <Kpi
            label="Called"
            value={String(summary.called_count)}
            detail={`${summary.called_percent}% of enquiries`}
            tone="purple"
          />
          <Kpi
            label="Not called yet"
            value={String(summary.not_called_count)}
            detail={`${summary.last_seven_days.not_called_count} from the last 7 days`}
            tone={summary.last_seven_days.not_called_count > 0 ? "red" : "slate"}
          />
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <div className="flex overflow-hidden rounded-md ring-1 ring-[#e6e8f1]" role="group" aria-label="Called">
          {calledFilters.map((filter) => (
            <button
              key={filter.code}
              type="button"
              className={`px-3 py-2 text-sm ${called === filter.code ? "bg-[#23253a] text-white" : "bg-white text-[#23253a]"}`}
              aria-pressed={called === filter.code}
              onClick={() => {
                setCalled(filter.code)
                setShowAll(false)
              }}
            >
              {filter.label}
            </button>
          ))}
        </div>
        <select
          className={fieldClass}
          aria-label="Came from"
          value={source}
          onChange={(event) => {
            setSource(event.target.value)
            setShowAll(false)
          }}
        >
          <option value="">All sources</option>
          {sources.map((item) => (
            <option key={item.code} value={item.code}>
              {item.label}
            </option>
          ))}
        </select>
        <input
          className={`${fieldClass} min-w-48 flex-1`}
          value={search}
          placeholder="Search name, mobile, or what they asked for"
          aria-label="Search enquiries"
          onChange={(event) => {
            setSearch(event.target.value)
            setShowAll(false)
          }}
        />
        <p className="max-w-sm text-sm text-[#6c7088]">
          Note down anyone who asks: name, phone, where they came from and what they asked for.
        </p>
        <button type="button" className={`ml-auto ${primaryClass}`} onClick={() => setCreating(true)}>
          + Enquiry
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

      {list ? (
        <>
          <div className="mt-4 max-w-full overflow-x-auto rounded-[14px] bg-white shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
            <table className="w-max min-w-[640px] text-left text-sm">
              <thead className="text-[#6c7088]">
                <tr className="border-b border-[#e6e8f1]">
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium">Name</th>
                  <th className="px-4 py-3 font-medium">Came from</th>
                  <th className="px-4 py-3 font-medium">Asked for</th>
                  <th className="px-4 py-3 font-medium">Called</th>
                </tr>
              </thead>
              <tbody>
                {visible.length === 0 ? (
                  <tr>
                    <td className="px-4 py-8 text-[#6c7088]" colSpan={5}>
                      Nothing here.
                    </td>
                  </tr>
                ) : (
                  visible.map((enquiry) => {
                    const cameFrom = sourceByCode(enquiry.source)
                    return (
                      <tr key={enquiry.id} className="border-b border-[#e6e8f1] last:border-0">
                        <td className="whitespace-nowrap px-4 py-3">{shortDate(enquiry.enquiry_date)}</td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <button
                            type="button"
                            className="font-semibold underline-offset-2 hover:underline"
                            onClick={() => setFollowUp(enquiry)}
                          >
                            {enquiry.customer_name}
                          </button>
                          <div className="text-[#6c7088]">{enquiry.mobile || "Number unavailable"}</div>
                        </td>
                        <td className="px-4 py-3">
                          <span className={pillClass(cameFrom?.tone ?? "slate")}>{sourceLabel(enquiry.source)}</span>
                        </td>
                        <td className="px-4 py-3">{enquiry.requirement ?? "—"}</td>
                        <td className="whitespace-nowrap px-4 py-3">
                          {enquiry.called && enquiry.first_call_date ? (
                            <>
                              <span className={pillClass("blue")}>Called</span>
                              <div className="mt-1 text-[#6c7088]">{shortDate(enquiry.first_call_date)}</div>
                            </>
                          ) : (
                            <button
                              type="button"
                              className="rounded-md bg-white px-3 py-1.5 text-sm ring-1 ring-[#e6e8f1] disabled:opacity-60"
                              disabled={busyId === enquiry.id}
                              onClick={() => onMarkCalled(enquiry)}
                            >
                              {busyId === enquiry.id ? "Saving…" : "Mark called"}
                            </button>
                          )}
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
          {list.items.length > 15 ? (
            <button type="button" className="mt-2 text-sm text-[#6c7088] underline" onClick={() => setShowAll((value) => !value)}>
              {showAll ? "Show fewer" : `Show all ${list.items.length}`}
            </button>
          ) : null}

          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
              <h3 className="font-semibold">
                Where they came from <span className="font-normal text-[#6c7088]">this month</span>
              </h3>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-[#6c7088]">
                    <tr>
                      <th className="py-2 font-medium">Came from</th>
                      <th className="py-2 text-right font-medium">Enquiries</th>
                      <th className="py-2 text-right font-medium">Called</th>
                      <th className="py-2 text-right font-medium">Not called</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary?.by_source.map((row) => (
                      <tr key={row.source} className="border-t border-[#e6e8f1]">
                        <td className="py-2">
                          <span className={pillClass(sourceByCode(row.source)?.tone ?? "slate")}>{sourceLabel(row.source)}</span>
                        </td>
                        <td className="py-2 text-right font-semibold">{row.enquiry_count}</td>
                        <td className="py-2 text-right">{row.called_count}</td>
                        <td className="py-2 text-right">{row.not_called_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
              <h3 className="font-semibold">Enquiry snapshot</h3>
              <dl className="mt-3 grid gap-3 text-sm">
                <Snapshot
                  label="Last 7 days"
                  value={`${summary?.last_seven_days.enquiry_count ?? 0} in the last 7 days; ${summary?.last_seven_days.called_count ?? 0} called, ${summary?.last_seven_days.not_called_count ?? 0} not yet.`}
                />
                <Snapshot label="Top source" value={topSourceLine(summary)} />
                <Snapshot
                  label="Waiting for a call"
                  value={`${summary?.not_called_count ?? 0} enquiries in this month.`}
                />
              </dl>
            </section>
          </div>
        </>
      ) : null}

      {creating ? (
        <NewEnquiryDialog
          onClose={() => setCreating(false)}
          onSaved={(name) => {
            setCalled("not")
            setSource("")
            setSearch("")
            setShowAll(false)
            refresh(`Enquiry saved · ${name}`)
          }}
        />
      ) : null}
      {followUp ? (
        <FollowUpDialog
          enquiry={followUp}
          onClose={() => setFollowUp(null)}
          onSaved={(name) => refresh(`Call saved · ${name}`)}
        />
      ) : null}
    </div>
  )
}

function topSourceLine(summary: EnquiryList["summary"] | undefined) {
  if (!summary || summary.enquiry_count === 0 || !summary.top_source) {
    return "No enquiries this month."
  }
  const row = summary.by_source.find((item) => item.source === summary.top_source)
  return `${sourceLabel(summary.top_source)} brings the most: ${row?.enquiry_count ?? 0} of ${summary.enquiry_count} in this month.`
}

function Kpi({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: string }) {
  const accent =
    tone === "red" ? "text-[#d9365a]" : tone === "purple" ? "text-[#8b4ccf]" : tone === "slate" ? "text-[#56607a]" : "text-[#f26a1b]"
  return (
    <section className="rounded-[14px] bg-white p-4 shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]">
      <p className="text-sm text-[#6c7088]">{label}</p>
      <p className={`mt-1 font-display text-3xl font-semibold ${accent}`}>{value}</p>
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
