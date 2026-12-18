import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router"
import { useAuth } from "../auth/AuthContext"
import { useDocumentTitle } from "../hooks/useDocumentTitle"
import { fetchDashboard } from "../services/dashboard"
import type { DashboardKpi, DashboardSnapshot } from "../types/dashboard"
import { errorMessage } from "../utils/errors"

const examples = [
  "MRF price +3% from 1 Jan",
  "Apollo scheme ₹150 off per tyre on 50+ tyres, 1–31 Dec",
  "Note: Bridgestone rep visiting Thursday",
  "Which credit notes are still to come?",
  "Who should we call?",
  "Margin on Apollo 185/65 R15",
]

const ICONS: Record<string, string> = {
  rupee: "M6 4h12M6 9h12M14 20L7 13h3a4 4 0 0 0 0-9",
  box: "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10",
  gift: "M4 11h16v10H4zM2 7h20v4H2zM12 7v14M12 7S10 2 7.5 3.5 9 7 12 7zM12 7s2-5 4.5-3.5S15 7 12 7z",
  truck: "M2 6h12v10H2zM14 10h4l3 3v3h-7M6 19a2 2 0 1 0 0-.1M17 19a2 2 0 1 0 0-.1",
  tyre: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-1a6 6 0 0 1 12 0v1M16 3.5a4 4 0 0 1 0 7.5M22 21v-1a6 6 0 0 0-4-5.6",
  repeat: "M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3",
  wrench: "M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z",
  alert: "M12 3l10 18H2zM12 10v5M12 18h.01",
}

function workshopParts(now: Date) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "numeric",
    hourCycle: "h23",
  }).formatToParts(now)
  const read = (type: Intl.DateTimeFormatPartTypes) => parts.find((part) => part.type === type)?.value ?? ""
  const hour = Number(read("hour"))
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening"
  return { greeting, date: `${read("day")} ${read("month")} ${read("year")}` }
}

function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? ""
}

function KpiIcon({ name }: { name: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ICONS[name] ?? ICONS.box} />
    </svg>
  )
}

function duePhrase(days: number): string {
  if (days === 0) return "today"
  if (days === 1) return "tomorrow"
  return `in ${days} days`
}

export function OverviewPage() {
  useDocumentTitle("Dashboard")
  const { user } = useAuth()
  const navigate = useNavigate()
  const [clock] = useState(() => workshopParts(new Date()))
  const [question, setQuestion] = useState("")
  const [notice, setNotice] = useState<string | null>(null)
  const [board, setBoard] = useState<DashboardSnapshot | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [showAll, setShowAll] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchDashboard(controller.signal)
      .then((snapshot) => {
        if (!controller.signal.aborted) {
          setBoard(snapshot)
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setBoard(null)
          setProblem(errorMessage(error, "The dashboard could not be loaded."))
        }
      })
    return () => controller.abort()
  }, [reloadKey])

  function ask(text: string) {
    const trimmed = text.trim()
    if (!trimmed) {
      setNotice("Type a question or an update.")
      return
    }
    setNotice("This assistant is not connected yet, so nothing was saved.")
  }

  function openKpi(card: DashboardKpi) {
    navigate(card.to)
  }

  const name = firstName(user?.name ?? "")
  const greeting = name ? `${clock.greeting}, ${name}` : clock.greeting
  const canSeeAccounts = Boolean(user?.modules.includes("accounts"))
  const schemes = board?.schemes ?? []
  const visibleSchemes = showAll ? schemes : schemes.slice(0, 6)
  const setup = board?.setup
  const width = setup && setup.total > 0 ? (setup.done / setup.total) * 100 : 0

  return (
    <div>
      <section className="ask card">
        <form
          className="ak-bar"
          onSubmit={(event) => {
            event.preventDefault()
            ask(question)
          }}
        >
          <span className="ak-ic" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.4A8 8 0 1 1 21 12z" />
              <path d="M8.5 11h7M8.5 14h4" />
            </svg>
          </span>
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask a question or make an update"
            aria-label="Ask a question or make an update"
            autoComplete="off"
          />
          <button className="btn pri" type="submit">
            Go
          </button>
        </form>
        <div className="ak-ch">
          {examples.map((example) => (
            <button
              key={example}
              type="button"
              className="chip"
              onClick={() => {
                setQuestion(example)
                ask(example)
              }}
            >
              {example}
            </button>
          ))}
        </div>
        {notice ? <div className="ak-res">{notice}</div> : null}
        <p className="ak-k">Recent updates</p>
        <p className="note">Updates made here show up in this list, with who made them.</p>
      </section>

      <section className="hero">
        <div className="hl">
          <div className="hk">{clock.date}</div>
          <h2>{greeting}</h2>
          <p>Sales, collection, schemes and stock, as of now.</p>
        </div>
      </section>

      {setup ? (
        <Link className="setupline" to={`/settings?tab=${setup.next}`}>
          <span>
            Setup <b>{setup.done} of {setup.total}</b> done
          </span>
          <span className="bar" aria-hidden="true">
            <i style={{ width: `${width}%` }} />
          </span>
          <span className="lk">Finish in Settings →</span>
        </Link>
      ) : null}

      {problem ? (
        <div className="card" role="alert">
          <p>{problem}</p>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setProblem(null)
              setReloadKey((value) => value + 1)
            }}
          >
            Try again
          </button>
        </div>
      ) : null}

      {!board && !problem ? <div className="card">Loading the dashboard…</div> : null}

      {board ? (
        <>
          <h2 className="sec">
            At a glance <small>this month so far vs the same days last month · money and stock as of now</small>
          </h2>
          <div className="kpis k5">
            {board.kpis.slice(0, 5).map((card) => (
              <button key={card.label} type="button" className="kpi" onClick={() => openKpi(card)}>
                <div className="kh">
                  <span className="kic" style={{ background: `var(--${card.tone}-soft)`, color: `var(--${card.tone})` }}>
                    <KpiIcon name={card.icon} />
                  </span>
                  <span className="lbl">{card.label}</span>
                </div>
                <div className="kb">
                  <div>
                    <div className="v">{card.value ?? "—"}</div>
                    <div className="s">
                      {card.alert ? <span className="dn">{card.detail.split(" · ")[0]}</span> : null}
                      {card.alert ? ` · ${card.detail.split(" · ").slice(1).join(" · ")}` : card.detail}
                    </div>
                  </div>
                </div>
              </button>
            ))}
          </div>
          <div className="kpis k5" style={{ marginTop: 12 }}>
            {board.kpis.slice(5).map((card) => (
              <button key={card.label} type="button" className="kpi" onClick={() => openKpi(card)}>
                <div className="kh">
                  <span className="kic" style={{ background: `var(--${card.tone}-soft)`, color: `var(--${card.tone})` }}>
                    <KpiIcon name={card.icon} />
                  </span>
                  <span className="lbl">{card.label}</span>
                </div>
                <div className="kb">
                  <div>
                    <div className="v">{card.value ?? "—"}</div>
                    <div className="s">{card.detail}</div>
                  </div>
                </div>
              </button>
            ))}
          </div>

          {board.gst || board.reminders.length > 0 ? (
            <>
              <h2 className="sec">Reminders</h2>
              {board.gst ? (
                <div className={`card gstrip${board.gst.soon ? " soon" : ""}`}>
                  <span className="kic gst-ic" aria-hidden="true">
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <rect x="3" y="5" width="18" height="16" rx="2" />
                      <path d="M16 3v4M8 3v4M3 10h18" />
                    </svg>
                  </span>
                  <div>
                    <b>GST due</b>
                    {board.gst.items.map((item) => (
                      <span key={`${item.form}-${item.period}`}>
                        {" "}
                        · {item.form} for {item.period} on <b>{item.due_label}</b>
                      </span>
                    ))}{" "}
                    <span className={board.gst.soon ? "dn" : "note"}>({duePhrase(board.gst.days)})</span>
                  </div>
                  <span className="sp" />
                  {canSeeAccounts ? (
                    <Link className="btn ghost sm" to="/accounts">
                      Summary for CA →
                    </Link>
                  ) : null}
                </div>
              ) : null}
              {board.reminders.length > 0 ? (
                <div className="rems">
                  {board.reminders.map((group) => (
                    <div key={group.title} className="card rem" style={{ borderTop: `4px solid var(--${group.tone})` }}>
                      <div className="row" style={{ gap: 8, marginBottom: 6 }}>
                        <span className="kic" style={{ width: 28, height: 28, borderRadius: 8, display: "inline-flex", alignItems: "center", justifyContent: "center", background: `var(--${group.tone}-soft)`, color: `var(--${group.tone})` }}>
                          <KpiIcon name={group.icon} />
                        </span>
                        <b>{group.title}</b>
                      </div>
                      <div className="note" style={{ marginBottom: 8 }}>
                        {group.subtitle}
                      </div>
                      {group.rows.map((row) => (
                        <div key={row.text} className="rrow">
                          <span>
                            {row.note_alert ? <span className="dn">{row.text}</span> : row.text}
                            {row.note ? <div className={row.note_alert ? "note dn" : "note"}>{row.note}</div> : null}
                          </span>
                          <b>{row.value}</b>
                          {row.action ? (
                            <Link className="btn ghost sm" to={row.action.to}>
                              {row.action.label}
                            </Link>
                          ) : null}
                        </div>
                      ))}
                      {group.footer.length > 0 ? (
                        <div className="note">
                          {group.footer.map((item) => (
                            <Link key={item.label} className="btn ghost sm" to={item.to}>
                              {item.label}
                            </Link>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}
            </>
          ) : null}

          <h2 className="sec">
            Scheme targets <small>open targets, nearest deadline first</small>
          </h2>
          <div className="card">
            <h3>
              Open targets <small>nearest deadline first</small>
              <span className="sp" />
              <Link className="btn ghost sm" to="/products?tab=sch">
                All schemes →
              </Link>
            </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>Target</th>
                    <th style={{ width: "22%" }}>Progress</th>
                    <th className="n">To go</th>
                    <th className="n">Days left</th>
                    <th className="n">Buy a week</th>
                    <th className="n">₹ at stake</th>
                    <th>At this pace</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleSchemes.map((scheme) => (
                    <tr key={scheme.id}>
                      <td>
                        <span className="dotb" style={{ background: scheme.brand_color }} />
                        <b>{scheme.name}</b>
                        <div className="note">
                          {scheme.period}
                          {scheme.gift ? ` · ${scheme.gift}` : ""}
                        </div>
                      </td>
                      <td>
                        <div className={`bar${scheme.bar ? ` ${scheme.bar}` : ""}`}>
                          <i style={{ width: `${Math.round(scheme.progress * 100)}%` }} />
                        </div>
                        <div className="note">{scheme.progress_label}</div>
                      </td>
                      <td className="n">
                        <b>{scheme.remaining_label}</b>
                      </td>
                      <td className={`n${scheme.days_left <= 15 ? " dn" : ""}`}>{scheme.days_left}</td>
                      <td className="n">{scheme.weekly_label}</td>
                      <td className="n">
                        <b>{scheme.stake_label}</b>
                      </td>
                      <td>
                        <span className={`pill ${scheme.on_pace ? "p-blue" : "p-red"}`}>{scheme.pace_label}</span>
                      </td>
                    </tr>
                  ))}
                  {schemes.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="empty">
                        Every running target is already reached.
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
            {schemes.length > 6 ? (
              <button type="button" className="btn ghost sm" style={{ marginTop: 8 }} onClick={() => setShowAll((value) => !value)}>
                {showAll ? "Show fewer" : `Show all ${schemes.length}`}
              </button>
            ) : null}
            <p className="note">Buy a week = what has to come in each week from now to reach the target. Achievement counts purchases from inward.</p>
          </div>
        </>
      ) : null}
    </div>
  )
}
