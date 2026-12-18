import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react"
import { addFollowUp, createEnquiry } from "../../services/crm"
import type { Enquiry, EnquirySource, FollowUpChoice, FollowUpOutcome, LostReason } from "../../types/crm"
import { errorMessage } from "../../utils/errors"
import {
  followUpChoices,
  lostReasons,
  outcomeLabel,
  outcomes,
  reasonLabel,
  shortDate,
  sourceLabel,
  sources,
} from "./labels"

const fieldClass = "w-full rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm"
const primaryClass = "rounded-md bg-[#f26a1b] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"
const quietClass = "rounded-md bg-white px-3 py-2 text-sm ring-1 ring-[#e6e8f1]"

function digitsOnly(value: string) {
  return value.replace(/\D/g, "")
}

const focusableSelector = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(",")

function focusableIn(container: HTMLElement) {
  return [...container.querySelectorAll<HTMLElement>(focusableSelector)].filter((element) => element.tabIndex >= 0)
}

function Dialog({
  title,
  eyebrow,
  onClose,
  children,
}: {
  title: string
  eyebrow: string
  onClose: () => void
  children: ReactNode
}) {
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)
  const onCloseRef = useRef(onClose)
  const openerRef = useRef<HTMLElement | null>(
    document.activeElement instanceof HTMLElement ? document.activeElement : null,
  )

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    const panel = panelRef.current
    const opener = openerRef.current
    if (panel && !panel.contains(document.activeElement)) {
      focusableIn(panel)[0]?.focus()
    }

    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault()
        onCloseRef.current()
        return
      }
      if (event.key !== "Tab" || !panel) {
        return
      }
      const items = focusableIn(panel)
      if (items.length === 0) {
        event.preventDefault()
        return
      }
      const first = items[0]
      const last = items[items.length - 1]
      const active = document.activeElement
      const inside = active instanceof Node && panel.contains(active)
      if (event.shiftKey) {
        if (!inside || active === first) {
          event.preventDefault()
          last.focus()
        }
      } else if (!inside || active === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener("keydown", onKey)
    return () => {
      document.removeEventListener("keydown", onKey)
      window.setTimeout(() => {
        if (panel?.isConnected) {
          return
        }
        if (opener?.isConnected) {
          opener.focus()
        }
      }, 0)
    }
  }, [])

  return (
    <div className="fixed inset-0 z-20 grid place-items-end bg-black/40 p-4 sm:place-items-center" onMouseDown={onClose}>
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-[14px] bg-white p-5 text-[#23253a] shadow-xl"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="flex items-start gap-3">
          <div>
            <p className="text-xs text-[#6c7088]">{eyebrow}</p>
            <h2 id={titleId} className="text-xl font-semibold">
              {title}
            </h2>
          </div>
          <button type="button" className={`ml-auto ${quietClass}`} onClick={onClose}>
            Cancel
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-[#6c7088]">{label}</span>
      {children}
    </label>
  )
}

export function NewEnquiryDialog({ onClose, onSaved }: { onClose: () => void; onSaved: (name: string) => void }) {
  const [name, setName] = useState("")
  const [mobile, setMobile] = useState("")
  const [source, setSource] = useState<EnquirySource>("phone_call")
  const [requirement, setRequirement] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const cleanedName = name.trim()
    if (!cleanedName || cleanedName.length > 120) {
      setError("Enter a name.")
      return
    }
    const digits = digitsOnly(mobile)
    if (digits.length !== 10 || !"6789".includes(digits[0] ?? "")) {
      setError("Enter a 10-digit mobile number.")
      return
    }
    const asked = requirement.trim()
    if (asked.length > 240) {
      setError("Choose a valid value.")
      return
    }
    setSaving(true)
    setError(null)
    try {
      const created = await createEnquiry({
        customer_name: cleanedName,
        mobile: digits,
        source,
        requirement: asked === "" ? null : asked,
      })
      onSaved(created.customer_name)
    } catch (caught) {
      setError(errorMessage(caught, "The enquiry could not be saved."))
      setSaving(false)
    }
  }

  return (
    <Dialog title="New enquiry" eyebrow="Enquiries" onClose={onClose}>
      <form className="mt-4 grid gap-3" onSubmit={submit}>
        <Field label="Name">
          <input className={fieldClass} value={name} onChange={(event) => setName(event.target.value)} autoFocus />
        </Field>
        <Field label="Phone">
          <input
            className={fieldClass}
            value={mobile}
            inputMode="tel"
            onChange={(event) => setMobile(event.target.value)}
          />
        </Field>
        <Field label="Came from">
          <select
            className={fieldClass}
            value={source}
            onChange={(event) => setSource(event.target.value as EnquirySource)}
          >
            {sources.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Asked for">
          <input
            className={fieldClass}
            value={requirement}
            placeholder="e.g. 4 tyres, 205/55 R16"
            onChange={(event) => setRequirement(event.target.value)}
          />
        </Field>
        {error ? (
          <p className="text-sm text-[#d9365a]" role="alert">
            {error}
          </p>
        ) : null}
        <div>
          <button type="submit" className={primaryClass} disabled={saving}>
            {saving ? "Saving…" : "Save enquiry"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

export function FollowUpDialog({
  enquiry,
  onClose,
  onSaved,
}: {
  enquiry: Enquiry
  onClose: () => void
  onSaved: (name: string) => void
}) {
  const [outcome, setOutcome] = useState<FollowUpOutcome>("will_come_in")
  const [reason, setReason] = useState<LostReason>("price_too_high")
  const [followUp, setFollowUp] = useState<FollowUpChoice>("in_3_days")
  const [note, setNote] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const history = [...enquiry.calls].reverse()

  async function submit(event: FormEvent) {
    event.preventDefault()
    const cleanedNote = note.trim()
    if (cleanedNote.length > 500) {
      setError("Choose a valid value.")
      return
    }
    setSaving(true)
    setError(null)
    try {
      const saved = await addFollowUp(enquiry.id, {
        outcome,
        follow_up: followUp,
        note: cleanedNote === "" ? null : cleanedNote,
        ...(outcome === "not_buying" ? { lost_reason: reason } : {}),
      })
      onSaved(saved.customer_name)
    } catch (caught) {
      setError(errorMessage(caught, "The call could not be saved."))
      setSaving(false)
    }
  }

  return (
    <Dialog title={enquiry.customer_name} eyebrow={`Enquiry · ${sourceLabel(enquiry.source)}`} onClose={onClose}>
      <p className="mt-1 text-sm text-[#6c7088]">
        {enquiry.mobile || "Number unavailable"} · asked on {shortDate(enquiry.enquiry_date)} · needs {enquiry.requirement ?? "—"}
      </p>
      {history.length > 0 ? (
        <div className="mt-4">
          <p className="text-xs text-[#6c7088]">Calls so far</p>
          <ul className="mt-1 grid gap-1 text-sm">
            {history.map((call) => (
              <li key={call.id}>
                <span className="font-medium">{shortDate(call.call_date)}</span>
                {" · "}
                {outcomeLabel(call.outcome)}
                {call.lost_reason ? ` · ${reasonLabel(call.lost_reason)}` : ""}
                {call.note ? `: ${call.note}` : ""}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <form className="mt-4 grid gap-3" onSubmit={submit}>
        <Field label="What happened">
          <select
            className={fieldClass}
            value={outcome}
            autoFocus
            onChange={(event) => setOutcome(event.target.value as FollowUpOutcome)}
          >
            {outcomes.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="If not buying, why">
          <select
            className={fieldClass}
            value={reason}
            onChange={(event) => setReason(event.target.value as LostReason)}
          >
            {lostReasons.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Call again">
          <select
            className={fieldClass}
            value={followUp}
            onChange={(event) => setFollowUp(event.target.value as FollowUpChoice)}
          >
            {followUpChoices.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Note">
          <input
            className={fieldClass}
            value={note}
            placeholder="optional"
            onChange={(event) => setNote(event.target.value)}
          />
        </Field>
        {error ? (
          <p className="text-sm text-[#d9365a]" role="alert">
            {error}
          </p>
        ) : null}
        <div>
          <button type="submit" className={primaryClass} disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
