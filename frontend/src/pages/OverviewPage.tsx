import { useEffect, useState } from "react"
import { Link } from "react-router"
import { StatusRow } from "../components/StatusRow"
import { useDocumentTitle } from "../hooks/useDocumentTitle"
import { useHealth } from "../hooks/useHealth"
import { fetchSetup } from "../services/setup"
import type { SetupSnapshot } from "../types/setup"

const examples = [
  "MRF price +3% from 1 Jan",
  "Apollo scheme ₹150 off per tyre on 50+ tyres, 1–31 Dec",
  "Note: Bridgestone rep visiting Thursday",
  "Which credit notes are still to come?",
  "Who should we call?",
  "Margin on Apollo 185/65 R15",
]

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

export function OverviewPage() {
  useDocumentTitle("Dashboard")
  const { state, reload } = useHealth()
  const [clock] = useState(() => workshopParts(new Date()))
  const [question, setQuestion] = useState("")
  const [notice, setNotice] = useState<string | null>(null)
  const [setup, setSetup] = useState<SetupSnapshot | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchSetup(controller.signal)
      .then((snapshot) => {
        if (!controller.signal.aborted) {
          setSetup(snapshot)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setSetup(null)
        }
      })
    return () => controller.abort()
  }, [])

  const apiTone = state.phase === "loading" ? "neutral" : state.phase === "unreachable" ? "bad" : "good"
  const apiValue =
    state.phase === "loading" ? "Checking" : state.phase === "unreachable" ? "Unreachable" : "Reachable"
  const databaseTone = state.phase !== "loaded" ? "neutral" : state.report.database === "ok" ? "good" : "bad"
  const databaseValue =
    state.phase === "loading"
      ? "Checking"
      : state.phase === "unreachable"
        ? "Unknown"
        : state.report.database === "ok"
          ? "Connected"
          : "Unavailable"

  const done = setup?.progress.completed ?? 0
  const total = setup?.progress.total ?? 0
  const width = total === 0 ? 0 : (done / total) * 100

  function ask(text: string) {
    const trimmed = text.trim()
    if (!trimmed) {
      setNotice("Type a question or an update.")
      return
    }
    setNotice("This assistant is not connected yet, so nothing was saved.")
  }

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
        <div>
          <div className="hk">{clock.date}</div>
          <h2>{clock.greeting}</h2>
          <p>Sales, collection, schemes and stock, as of now.</p>
        </div>
      </section>

      {setup && done < total ? (
        <Link className="setupline" to="/setup">
          <span>
            Setup <b>{done} of {total}</b> done
          </span>
          <span className="bar" aria-hidden="true">
            <i style={{ width: `${width}%` }} />
          </span>
          <span className="lk">Finish in Settings →</span>
        </Link>
      ) : null}

      <section className="card" aria-live="polite">
        <h3 className="m-0 text-[15px] font-semibold">Connection</h3>
        <dl className="mt-2">
          <StatusRow label="API" value={apiValue} tone={apiTone} />
          <StatusRow label="Database" value={databaseValue} tone={databaseTone} />
        </dl>
        {state.phase === "unreachable" ? (
          <p className="mt-3 text-sm text-red-800" role="alert">
            The API did not respond. Start the backend, then check again.
          </p>
        ) : null}
        {state.phase === "loaded" && state.report.database !== "ok" ? (
          <p className="mt-3 text-sm text-red-800" role="alert">
            The API is up and PostgreSQL is not. Check DATABASE_URL and that the database is running.
          </p>
        ) : null}
        <button type="button" className="btn mt-4" onClick={reload}>
          Check again
        </button>
      </section>
    </div>
  )
}
