import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react"
import { addPipelineCall, createPipelineAccount, updatePipelineAccount } from "../../services/crm"
import type {
  BusinessType,
  FollowUpChoice,
  PipelineAccount,
  PipelineOutcome,
  PipelineStage,
} from "../../types/crm"
import { errorMessage } from "../../utils/errors"
import {
  businessTypeLabel,
  businessTypes,
  followUpChoices,
  pipelineOutcomeLabel,
  pipelineOutcomes,
  pipelineStages,
  shortDate,
} from "./labels"
import { accountFields, callNote, type AccountFormValues } from "./pipelineView"

const fieldClass = "w-full rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm"
const primaryClass = "rounded-md bg-[#f26a1b] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"
const quietClass = "rounded-md bg-white px-3 py-2 text-sm ring-1 ring-[#e6e8f1]"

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
  const openerRef = useRef<HTMLElement | null>(document.activeElement instanceof HTMLElement ? document.activeElement : null)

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
        className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-[14px] bg-white p-5 text-[#23253a] shadow-xl"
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

const emptyForm: AccountFormValues = {
  business_name: "",
  business_type: "taxi_operator",
  contact_name: "",
  mobile: "",
  vehicle_count: "",
  tyres_per_year: "",
  current_supplier: "",
}

function AccountFields({
  form,
  onChange,
}: {
  form: AccountFormValues
  onChange: (next: AccountFormValues) => void
}) {
  function set<Key extends keyof AccountFormValues>(key: Key, value: AccountFormValues[Key]) {
    onChange({ ...form, [key]: value })
  }

  return (
    <>
      <Field label="Business name">
        <input
          className={fieldClass}
          value={form.business_name}
          autoFocus
          onChange={(event) => set("business_name", event.target.value)}
        />
      </Field>
      <Field label="Type">
        <select
          className={fieldClass}
          value={form.business_type}
          onChange={(event) => set("business_type", event.target.value as BusinessType)}
        >
          {businessTypes.map((item) => (
            <option key={item.code} value={item.code}>
              {item.label}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Contact person">
        <input className={fieldClass} value={form.contact_name} onChange={(event) => set("contact_name", event.target.value)} />
      </Field>
      <Field label="Phone">
        <input
          className={fieldClass}
          value={form.mobile}
          inputMode="tel"
          onChange={(event) => set("mobile", event.target.value)}
        />
      </Field>
      <Field label="Vehicles">
        <input
          className={fieldClass}
          value={form.vehicle_count}
          inputMode="numeric"
          onChange={(event) => set("vehicle_count", event.target.value)}
        />
      </Field>
      <Field label="Tyres a year (estimate)">
        <input
          className={fieldClass}
          value={form.tyres_per_year}
          inputMode="numeric"
          onChange={(event) => set("tyres_per_year", event.target.value)}
        />
      </Field>
      <div className="sm:col-span-2">
        <Field label="Buys tyres from now">
          <input
            className={fieldClass}
            value={form.current_supplier}
            placeholder="e.g. dealer in Aluva"
            onChange={(event) => set("current_supplier", event.target.value)}
          />
        </Field>
      </div>
    </>
  )
}

export function AddBusinessDialog({ onClose, onSaved }: { onClose: () => void; onSaved: (name: string) => void }) {
  const [form, setForm] = useState<AccountFormValues>(emptyForm)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = accountFields(form)
    if ("error" in parsed) {
      setError(parsed.error)
      return
    }
    setSaving(true)
    setError(null)
    try {
      const created = await createPipelineAccount(parsed.value)
      onSaved(created.business_name)
    } catch (caught) {
      setError(errorMessage(caught, "The business could not be saved."))
      setSaving(false)
    }
  }

  return (
    <Dialog title="Add a business" eyebrow="Business accounts" onClose={onClose}>
      <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={submit}>
        <AccountFields form={form} onChange={setForm} />
        {error ? (
          <p className="text-sm text-[#d9365a] sm:col-span-2" role="alert">
            {error}
          </p>
        ) : null}
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <button type="submit" className={primaryClass} disabled={saving}>
            {saving ? "Saving…" : "Add business"}
          </button>
          <p className="text-sm text-[#6c7088]">No call is recorded yet. The follow-up date is today.</p>
        </div>
      </form>
    </Dialog>
  )
}

function formFromAccount(account: PipelineAccount): AccountFormValues {
  return {
    business_name: account.business_name,
    business_type: account.business_type,
    contact_name: account.contact_name ?? "",
    mobile: account.mobile ?? "",
    vehicle_count: String(account.vehicle_count),
    tyres_per_year: String(account.tyres_per_year),
    current_supplier: account.current_supplier,
  }
}

export function AccountDialog({
  account,
  onClose,
  onUpdated,
}: {
  account: PipelineAccount
  onClose: () => void
  onUpdated: (account: PipelineAccount, message: string) => void
}) {
  const [tracked, setTracked] = useState(account)
  const [form, setForm] = useState<AccountFormValues>(() => formFromAccount(account))
  const [outcome, setOutcome] = useState<PipelineOutcome>("interested")
  const [stage, setStage] = useState<PipelineStage>(account.stage)
  const [followUp, setFollowUp] = useState<FollowUpChoice>("in_a_week")
  const [note, setNote] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [savingDetails, setSavingDetails] = useState(false)
  const [savingCall, setSavingCall] = useState(false)
  if (tracked !== account) {
    setTracked(account)
    setForm(formFromAccount(account))
    setStage(account.stage)
    setNote("")
    setError(null)
  }
  const history = [...account.calls].reverse()

  async function saveDetails(event: FormEvent) {
    event.preventDefault()
    const parsed = accountFields(form)
    if ("error" in parsed) {
      setError(parsed.error)
      return
    }
    setSavingDetails(true)
    setError(null)
    try {
      const saved = await updatePipelineAccount(account.id, parsed.value)
      onUpdated(saved, `Details saved · ${saved.business_name}`)
    } catch (caught) {
      setError(errorMessage(caught, "The business could not be saved."))
    } finally {
      setSavingDetails(false)
    }
  }

  async function saveCall(event: FormEvent) {
    event.preventDefault()
    const parsedNote = callNote(note)
    if ("error" in parsedNote) {
      setError(parsedNote.error)
      return
    }
    setSavingCall(true)
    setError(null)
    try {
      const saved = await addPipelineCall(account.id, {
        outcome,
        stage,
        follow_up: followUp,
        note: parsedNote.value,
      })
      const when = saved.next_follow_up ? ` · next call ${shortDate(saved.next_follow_up)}` : ""
      onUpdated(saved, `Call saved · ${saved.business_name}${when}`)
    } catch (caught) {
      setError(errorMessage(caught, "The call could not be saved."))
    } finally {
      setSavingCall(false)
    }
  }

  return (
    <Dialog
      title={account.business_name}
      eyebrow={`${businessTypeLabel(account.business_type)} · ${account.vehicle_count} vehicles`}
      onClose={onClose}
    >
      <p className="mt-1 text-sm text-[#6c7088]">
        {account.contact_name ?? "—"} · {account.mobile ?? "—"}
      </p>
      {history.length > 0 ? (
        <div className="mt-4">
          <p className="text-xs text-[#6c7088]">Call history</p>
          <ul className="mt-1 grid gap-1 text-sm">
            {history.map((call) => (
              <li key={call.id}>
                <span className="font-medium">
                  {shortDate(call.call_date)} · {pipelineOutcomeLabel(call.outcome)}
                  {call.note ? `: ${call.note}` : ""}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={saveDetails}>
        <AccountFields form={form} onChange={setForm} />
        <div className="sm:col-span-2">
          <button type="submit" className={quietClass} disabled={savingDetails}>
            {savingDetails ? "Saving…" : "Save details"}
          </button>
        </div>
      </form>
      <form className="mt-4 grid gap-3 border-t border-[#e6e8f1] pt-4" onSubmit={saveCall}>
        <Field label="Outcome">
          <select
            className={fieldClass}
            value={outcome}
            onChange={(event) => setOutcome(event.target.value as PipelineOutcome)}
          >
            {pipelineOutcomes.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Stage">
          <select className={fieldClass} value={stage} onChange={(event) => setStage(event.target.value as PipelineStage)}>
            {pipelineStages.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Next call">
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
        <Field label="Update">
          <input
            className={fieldClass}
            value={note}
            placeholder="e.g. wants fleet price for 20 tyres"
            onChange={(event) => setNote(event.target.value)}
          />
        </Field>
        {error ? (
          <p className="text-sm text-[#d9365a]" role="alert">
            {error}
          </p>
        ) : null}
        <div>
          <button type="submit" className={primaryClass} disabled={savingCall}>
            {savingCall ? "Saving…" : "Save call"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
