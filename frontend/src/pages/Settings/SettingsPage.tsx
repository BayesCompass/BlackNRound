import { useCallback, useEffect, useState } from "react"
import { Link, useSearchParams } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchDemoMode } from "../../services/demo"
import {
  changePassword,
  createLocation,
  createStaff,
  createSupplier,
  fetchActivity,
  fetchBillingRules,
  fetchBusiness,
  fetchDiscounts,
  fetchLocations,
  fetchSession,
  fetchStaff,
  fetchSuppliers,
  finishWizard,
  removeLocation,
  removeLogo,
  resetStaffPassword,
  saveBillingRules,
  saveBusiness,
  saveGst,
  saveLogo,
  signIn,
  updateLocation,
  updateStaff,
  updateSupplier,
} from "../../services/settings"
import type {
  ActivityItem,
  BillingRules,
  BusinessProfile,
  DiscountLimits,
  SessionUser,
  StaffMember,
  Supplier,
  WorkshopLocation,
} from "../../types/settings"
import { OpeningStockDialog } from "./OpeningStockDialog"
import { errorMessage } from "../../utils/errors"
import {
  BRANDS,
  EMAIL_RE,
  GSTIN_RE,
  creditDays,
  loginDigits,
  validLoginMobile,
  ROLE_INFO,
  countLabel,
  inr,
  percentLabel,
  stateOf,
  stockValue,
  whenLabel,
} from "./reference"

type Sub = "biz" | "locs" | "sup" | "users"
type Phase =
  | { kind: "loading" }
  | { kind: "signed-out" }
  | { kind: "password" }
  | { kind: "denied" }
  | { kind: "ready" }
  | { kind: "error"; message: string }

type Book = {
  business: BusinessProfile | null
  billingRules: BillingRules | null
  locations: WorkshopLocation[]
  suppliers: Supplier[]
  staff: StaffMember[]
  discounts: DiscountLimits | null
  activity: ActivityItem[]
}

const emptyBook = (): Book => ({
  business: null,
  billingRules: null,
  locations: [],
  suppliers: [],
  staff: [],
  discounts: null,
  activity: [],
})

export function SettingsPage() {
  useDocumentTitle("Settings")
  const [searchParams] = useSearchParams()
  const tabParam = searchParams.get("tab")
  const initialSub: Sub = tabParam === "users" ? "users" : tabParam === "locs" ? "locs" : tabParam === "sup" ? "sup" : "biz"
  const [phase, setPhase] = useState<Phase>({ kind: "loading" })
  const [me, setMe] = useState<SessionUser | null>(null)
  const [book, setBook] = useState<Book>(emptyBook)
  const [sub, setSub] = useState<Sub>(initialSub)
  const [toast, setToast] = useState("")
  const [wizard, setWizard] = useState(false)
  const [passwordNotice, setPasswordNotice] = useState<{ name: string; mobile: string; password: string } | null>(null)
  const [opening, setOpening] = useState<WorkshopLocation | null>(null)

  const notify = useCallback((message: string) => {
    setToast(message)
    window.setTimeout(() => setToast((current) => (current === message ? "" : current)), 3200)
  }, [])

  const load = useCallback(async (person: SessionUser) => {
    const actions = new Set(person.actions)
    const next = emptyBook()
    if (actions.has("business")) {
      const [business, rules] = await Promise.all([fetchBusiness(), fetchBillingRules()])
      next.business = business
      next.billingRules = rules
    }
    if (actions.has("locations")) {
      next.locations = await fetchLocations()
    }
    if (actions.has("suppliers")) {
      next.suppliers = await fetchSuppliers()
    }
    if (actions.has("staff")) {
      const [staff, discounts, activity] = await Promise.all([fetchStaff(), fetchDiscounts(), fetchActivity()])
      next.staff = staff
      next.discounts = discounts
      next.activity = activity
    }
    setBook(next)
    setPhase({ kind: "ready" })
  }, [])

  const refresh = useCallback(async () => {
    const demo = await fetchDemoMode().catch(() => false)
    const person = await fetchSession()
    setMe(person)
    if (!demo && person.must_change_password) {
      setPhase({ kind: "password" })
      return
    }
    if (!demo && !person.modules.includes("settings")) {
      setPhase({ kind: "denied" })
      return
    }
    await load(person)
  }, [load])

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([fetchDemoMode().catch(() => false), fetchSession()])
      .then(([demo, person]) => {
        if (controller.signal.aborted) {
          return
        }
        setMe(person)
        if (!demo && person.must_change_password) {
          setPhase({ kind: "password" })
          return
        }
        if (!demo && !person.modules.includes("settings")) {
          setPhase({ kind: "denied" })
          return
        }
        const requested = new URLSearchParams(window.location.search).get("tab")
        if (requested === "users" && person.actions.includes("staff")) {
          setSub("users")
        } else if (requested === "locs" && person.actions.includes("locations")) {
          setSub("locs")
        } else if (requested === "sup" && person.actions.includes("suppliers")) {
          setSub("sup")
        } else {
          setSub(person.actions.includes("business") ? "biz" : "sup")
        }
        return load(person)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return
        }
        const message = errorMessage(error, "Settings could not be loaded.")
        if (message === "Sign in required.") {
          void fetchDemoMode()
            .then((demo) => {
              if (!controller.signal.aborted) {
                setPhase(demo ? { kind: "error", message: "Settings could not be loaded." } : { kind: "signed-out" })
              }
            })
            .catch(() => {
              if (!controller.signal.aborted) {
                setPhase({ kind: "signed-out" })
              }
            })
          return
        }
        setPhase({ kind: "error", message })
      })
    return () => controller.abort()
  }, [load])

  const actions = new Set(me?.actions ?? [])
  const activeLocations = book.locations.filter((location) => location.is_active)
  const activeStaff = book.staff.filter((person) => person.is_active).length

  return (
    <div className="settings">
      {phase.kind === "loading" ? <section className="card">Loading settings…</section> : null}
      {phase.kind === "error" ? (
        <section className="card">
          <h3>Settings</h3>
          <p className="note">{phase.message}</p>
          <button className="btn" type="button" onClick={() => void refresh().catch((error: unknown) => notify(errorMessage(error, "Settings could not be loaded.")))}>
            Try again
          </button>
        </section>
      ) : null}
      {phase.kind === "signed-out" ? <SignIn onDone={() => void refresh()} onError={notify} /> : null}
      {phase.kind === "password" ? <PasswordChange onDone={() => void refresh()} onError={notify} /> : null}
      {phase.kind === "denied" ? (
        <section className="card">
          <h3>Settings</h3>
          <p className="note">You can't open this.</p>
        </section>
      ) : null}
      {phase.kind === "ready" && me ? (
        <>
          {actions.has("business") ? (
            <>
              <div className="row" style={{ marginBottom: 16 }}>
                <Link className="btn sm" to="/setup">
                  Monthly expenses
                </Link>
                <span className="sp" />
                <button className="btn pri sm" type="button" onClick={() => setWizard(true)}>
                  Run setup wizard
                </button>
              </div>
              <SetupStrip book={book} activeLocations={activeLocations} onGo={setSub} />
              <div className="subtabs">
                <Tab current={sub} id="biz" label="Business details" onPick={setSub} />
                <Tab current={sub} id="locs" label="Stores & godowns" count={activeLocations.length} onPick={setSub} />
                <Tab current={sub} id="sup" label="Suppliers" count={book.suppliers.length} onPick={setSub} />
                <Tab current={sub} id="users" label="Staff & roles" count={activeStaff} onPick={setSub} />
              </div>
            </>
          ) : (
            <div className="subtabs">
              <Tab current="sup" id="sup" label="Suppliers" count={book.suppliers.length} onPick={setSub} />
            </div>
          )}
          {sub === "biz" && book.business ? (
            <BusinessPanels
              profile={book.business}
              rules={book.billingRules}
              onSaved={(profile, message) => {
                setBook((current) => ({ ...current, business: profile }))
                if (message) {
                  notify(message)
                }
              }}
              onRulesSaved={(rules, message) => {
                setBook((current) => ({
                  ...current,
                  billingRules: rules,
                  discounts: current.discounts
                    ? {
                        ...current.discounts,
                        owner_percent: rules.owner_percent,
                        manager_percent: rules.manager_percent,
                        counter_percent: rules.counter_percent,
                      }
                    : current.discounts,
                }))
                if (message) {
                  notify(message)
                }
              }}
              onError={notify}
            />
          ) : null}
          {sub === "locs" && actions.has("locations") ? (
            <LocationsPanel
              locations={activeLocations}
              onChanged={() => void refresh().catch((error: unknown) => notify(errorMessage(error, "Settings could not be loaded.")))}
              onNotify={notify}
              onOpening={setOpening}
            />
          ) : null}
          {sub === "sup" && actions.has("suppliers") ? (
            <SuppliersPanel
              suppliers={book.suppliers}
              onChanged={() => void refresh().catch((error: unknown) => notify(errorMessage(error, "Settings could not be loaded.")))}
              onNotify={notify}
            />
          ) : null}
          {sub === "users" && actions.has("staff") && book.discounts ? (
            <StaffPanels
              me={me}
              staff={book.staff}
              locations={activeLocations}
              discounts={book.discounts}
              activity={book.activity}
              onChanged={() => void refresh().catch((error: unknown) => notify(errorMessage(error, "Settings could not be loaded.")))}
              onNotify={notify}
              onPassword={setPasswordNotice}
            />
          ) : null}
        </>
      ) : null}
      {wizard && book.business && me ? (
        <Wizard
          profile={book.business}
          ownerName={me.name}
          ownerMobile={me.mobile}
          ownerEmail={book.staff.find((person) => person.id === me.id)?.email ?? ""}
          shopName={activeLocations.find((location) => location.is_main)?.name ?? "Shop"}
          godowns={activeLocations.filter((location) => !location.is_main).map((location) => location.name)}
          onClose={() => setWizard(false)}
          onSaved={(message) => {
            setWizard(false)
            notify(message)
            void refresh()
          }}
          onError={notify}
        />
      ) : null}
      {passwordNotice ? (
        <div className="modal">
          <div className="box" role="dialog" aria-labelledby="temp-title">
            <div className="lbl">One-time password</div>
            <h2 id="temp-title" style={{ margin: "2px 0 0", fontFamily: "var(--font-display)" }}>
              {passwordNotice.name}
            </h2>
            <p className="note">
              Give {passwordNotice.name} this password for {passwordNotice.mobile}. It is shown once. They choose their own password at the next sign-in.
            </p>
            <p>
              <b>{passwordNotice.password}</b>
            </p>
            <button className="btn pri" type="button" onClick={() => setPasswordNotice(null)}>
              Close
            </button>
          </div>
        </div>
      ) : null}
      {opening ? (
        <OpeningStockDialog
          location={opening}
          onClose={() => setOpening(null)}
          onSaved={(message) => {
            notify(message)
            if (me) {
              void load(me)
            }
          }}
        />
      ) : null}
      {toast ? <div className="toast">{toast}</div> : null}
    </div>
  )
}

function Tab({
  current,
  id,
  label,
  count,
  onPick,
}: {
  current: Sub
  id: Sub
  label: string
  count?: number
  onPick: (id: Sub) => void
}) {
  return (
    <button className={current === id ? "on" : undefined} type="button" onClick={() => onPick(id)}>
      {label}
      {count != null ? <span className="ct">{count}</span> : null}
    </button>
  )
}

function SignIn({ onDone, onError }: { onDone: () => void; onError: (message: string) => void }) {
  const [mobile, setMobile] = useState("")
  const [password, setPassword] = useState("")
  return (
    <section className="card">
      <h3>Sign in</h3>
      <p className="note">Use the mobile number and password for this workshop.</p>
      <div className="form" style={{ marginTop: 12 }}>
        <Field label="Mobile" value={mobile} onChange={setMobile} inputMode="tel" />
        <Field label="Password" value={password} onChange={setPassword} type="password" />
      </div>
      <div className="row" style={{ marginTop: 16 }}>
        <button
          className="btn pri"
          type="button"
          onClick={() => {
            const digits = loginDigits(mobile)
            if (!validLoginMobile(digits)) {
              onError("Enter a 10-digit mobile number starting with 6, 7, 8 or 9.")
              return
            }
            void signIn(digits, password)
              .then(onDone)
              .catch((error: unknown) => onError(errorMessage(error, "The mobile number or password is not right.")))
          }}
        >
          Sign in
        </button>
      </div>
    </section>
  )
}

function PasswordChange({ onDone, onError }: { onDone: () => void; onError: (message: string) => void }) {
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  return (
    <section className="card">
      <h3>Choose your password</h3>
      <p className="note">The temporary password has to be replaced before Settings opens.</p>
      <div className="form" style={{ marginTop: 12 }}>
        <Field label="Current password" value={current} onChange={setCurrent} type="password" />
        <Field label="New password" value={next} onChange={setNext} type="password" />
      </div>
      <div className="row" style={{ marginTop: 16 }}>
        <button
          className="btn pri"
          type="button"
          onClick={() => {
            void changePassword(current, next)
              .then(onDone)
              .catch((error: unknown) => onError(errorMessage(error, "The password was not changed.")))
          }}
        >
          Save
        </button>
      </div>
    </section>
  )
}

function SetupStrip({
  book,
  activeLocations,
  onGo,
}: {
  book: Book
  activeLocations: WorkshopLocation[]
  onGo: (sub: Sub) => void
}) {
  const profile = book.business
  const items: { id: Sub; n: string; ok: boolean }[] = [
    {
      id: "biz",
      n: "Business details",
      ok: Boolean(
        profile &&
          profile.address &&
          profile.address !== "Shop address, City, PIN" &&
          profile.phone &&
          GSTIN_RE.test(profile.gstin),
      ),
    },
    { id: "locs", n: "Stores & godowns", ok: activeLocations.length > 0 && openingStockReady(activeLocations) },
    { id: "sup", n: "Suppliers", ok: book.suppliers.length > 0 },
    { id: "users", n: "Staff & roles", ok: book.staff.length > 1 },
  ]
  const done = items.filter((item) => item.ok).length
  if (done === items.length) {
    return null
  }
  const next = items.find((item) => !item.ok)
  if (!next) {
    return null
  }
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <div className="row" style={{ gap: 14 }}>
        <b>
          Setup {done} of {items.length} done
        </b>
        <span className="bar" style={{ flex: 1, margin: 0 }}>
          <i style={{ width: `${(done / items.length) * 100}%` }} />
        </span>
        <span className="note">Next: {next.n}</span>
        <button className="btn pri sm" type="button" onClick={() => onGo(next.id)}>
          Do it now
        </button>
      </div>
    </div>
  )
}

function activityWhat(item: ActivityItem): string {
  if (item.action === "auth.login") {
    return "Signed in"
  }
  if (item.action === "auth.logout") {
    return "Signed out"
  }
  if (item.action === "auth.login_failed") {
    return "Sign-in failed"
  }
  return item.detail ?? item.action
}

function openingStockReady(locations: WorkshopLocation[]): boolean {
  return locations.some((location) => location.lots_recorded || (location.tyre_count ?? 0) > 0)
}

function perTyreHeld(cost: number, held: number): string {
  return cost && held ? inr(cost / held) : "—"
}

function Field({
  label,
  value,
  onChange,
  placeholder,
  type = "text",
  inputMode,
  disabled,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder?: string
  type?: string
  inputMode?: "text" | "tel" | "numeric" | "decimal" | "email"
  disabled?: boolean
}) {
  return (
    <div className="f">
      <label>
        {label}
        <input
          value={value}
          placeholder={placeholder}
          type={type}
          inputMode={inputMode}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
        />
      </label>
    </div>
  )
}

function BusinessPanels({
  profile,
  rules,
  onSaved,
  onRulesSaved,
  onError,
}: {
  profile: BusinessProfile
  rules: BillingRules | null
  onSaved: (profile: BusinessProfile, message: string | null) => void
  onRulesSaved: (rules: BillingRules, message: string | null) => void
  onError: (message: string) => void
}) {
  const [trade, setTrade] = useState(profile.trade_name)
  const [legal, setLegal] = useState(profile.legal_name)
  const [gstin, setGstin] = useState(profile.gstin)
  const [phone, setPhone] = useState(profile.phone)
  const [email, setEmail] = useState(profile.email)
  const [address, setAddress] = useState(profile.address)
  const [filing, setFiling] = useState(profile.gst_filing)
  const [caName, setCaName] = useState(profile.ca_name)
  const [caEmail, setCaEmail] = useState(profile.ca_email)

  useEffect(() => {
    setTrade(profile.trade_name)
    setLegal(profile.legal_name)
    setGstin(profile.gstin)
    setPhone(profile.phone)
    setEmail(profile.email)
    setAddress(profile.address)
    setFiling(profile.gst_filing)
    setCaName(profile.ca_name)
    setCaEmail(profile.ca_email)
  }, [profile])

  return (
    <>
      <section className="card">
        <h3>
          Business details <small>printed on every bill; the GSTIN sets your home state for GST</small>
        </h3>
        <div className="form">
          <Field label="Trade name (on the bill)" value={trade} onChange={setTrade} />
          <Field label="Legal name (as on GST)" value={legal} onChange={setLegal} />
          <Field label="GSTIN" value={gstin} onChange={setGstin} placeholder="15 characters" />
          <Field label="Phone" value={phone} onChange={setPhone} placeholder="Shop phone" />
          <Field label="Email" value={email} onChange={setEmail} placeholder="accounts@yourshop.com" />
        </div>
        <div className="form" style={{ marginTop: 12 }}>
          <div className="f">
            <label>
              Address
              <textarea rows={2} value={address} onChange={(event) => setAddress(event.target.value)} />
            </label>
          </div>
        </div>
        <div className="form" style={{ marginTop: 12 }}>
          <div className="f">
            <label>
              Logo on the bill (optional)
              <input
                type="file"
                accept="image/*"
                onChange={(event) => {
                  const file = event.target.files?.[0]
                  event.target.value = ""
                  if (!file) {
                    return
                  }
                  if (file.size > 400 * 1024) {
                    onError("Use a logo under 400 KB.")
                    return
                  }
                  const reader = new FileReader()
                  reader.onload = () => {
                    if (typeof reader.result !== "string") {
                      return
                    }
                    void saveLogo(reader.result)
                      .then((saved) => onSaved(saved, saved.message ?? "Logo added to the bill."))
                      .catch((error: unknown) => onError(errorMessage(error, "Use a logo under 400 KB.")))
                  }
                  reader.readAsDataURL(file)
                }}
              />
            </label>
          </div>
        </div>
        {profile.logo ? (
          <div className="row" style={{ marginTop: 8, gap: 10 }}>
            <img src={profile.logo} alt="Logo" style={{ maxHeight: 40, borderRadius: 6 }} />
            <button
              className="btn ghost sm"
              type="button"
              onClick={() => {
                void removeLogo()
                  .then((saved) => onSaved(saved, null))
                  .catch((error: unknown) => onError(errorMessage(error, "The logo was not removed.")))
              }}
            >
              Remove logo
            </button>
          </div>
        ) : null}
        <div className="row" style={{ marginTop: 16 }}>
          <button
            className="btn pri"
            type="button"
            onClick={() => {
              const name = trade.trim()
              const gst = gstin.toUpperCase().replace(/\s/g, "")
              if (!name) {
                onError("Enter the trade name.")
                return
              }
              if (!GSTIN_RE.test(gst)) {
                onError("That GSTIN doesn’t look right: 15 characters, e.g. 32ABCDE1234F1Z5.")
                return
              }
              const mail = email.trim()
              if (mail && !EMAIL_RE.test(mail)) {
                onError("That email doesn’t look right.")
                return
              }
              void saveBusiness({
                trade_name: name,
                legal_name: legal.trim(),
                gstin: gst,
                phone: phone.trim(),
                email: mail,
                address: address.trim(),
              })
                .then((saved) => onSaved(saved, saved.message ?? "Business details saved."))
                .catch((error: unknown) => onError(errorMessage(error, "Business details were not saved.")))
            }}
          >
            Save business details
          </button>
          <span className="note">Home state: {stateOf(profile.gstin) || "—"}</span>
        </div>
      </section>
      <section className="card stack">
        <h3>
          GST filing and your CA <small>sets the due dates, the dashboard reminders and the summary for your CA</small>
        </h3>
        <div className="f">
          <label>You file GST</label>
          <div className="seg big">
            {(["Monthly", "Quarterly"] as const).map((choice) => (
              <button key={choice} className={filing === choice ? "on" : undefined} type="button" onClick={() => setFiling(choice)}>
                {choice}
              </button>
            ))}
          </div>
        </div>
        <div className="form" style={{ marginTop: 12 }}>
          <Field label="CA name" value={caName} onChange={setCaName} placeholder="Your chartered accountant" />
          <Field label="CA email" value={caEmail} onChange={setCaEmail} placeholder="ca@firm.com" />
        </div>
        <div className="row" style={{ marginTop: 16 }}>
          <button
            className="btn pri"
            type="button"
            onClick={() => {
              const mail = caEmail.trim()
              if (mail && !/.+@.+\..+/.test(mail)) {
                onError("That email doesn’t look right.")
                return
              }
              void saveGst({ gst_filing: filing, ca_name: caName.trim(), ca_email: mail })
                .then((saved) => onSaved(saved, saved.message ?? `Saved. Reminders now follow ${filing.toLowerCase()} filing.`))
                .catch((error: unknown) => onError(errorMessage(error, "GST filing was not saved.")))
            }}
          >
            Save
          </button>
          <span className="note">Home state {stateOf(profile.gstin) || "—"}; GSTR-3B due dates follow it.</span>
        </div>
      </section>
      {rules ? <BillingRulesCard rules={rules} onSaved={onRulesSaved} onError={onError} /> : null}
    </>
  )
}

function BillingRulesCard({
  rules,
  onSaved,
  onError,
}: {
  rules: BillingRules
  onSaved: (rules: BillingRules, message: string | null) => void
  onError: (message: string) => void
}) {
  const [prefix, setPrefix] = useState(rules.bill_prefix)
  const [nextNumber, setNextNumber] = useState(String(rules.next_bill_number))
  const [ownerCap, setOwnerCap] = useState(rules.owner_percent)
  const [managerCap, setManagerCap] = useState(rules.manager_percent)
  const [counterCap, setCounterCap] = useState(rules.counter_percent)
  const [footer, setFooter] = useState(rules.bill_footer)
  useEffect(() => {
    setPrefix(rules.bill_prefix)
    setNextNumber(String(rules.next_bill_number))
    setOwnerCap(rules.owner_percent)
    setManagerCap(rules.manager_percent)
    setCounterCap(rules.counter_percent)
    setFooter(rules.bill_footer)
  }, [rules])
  const parsedNext = Number(nextNumber)
  const nextLabel = prefix.trim() && Number.isInteger(parsedNext) && parsedNext >= 1 ? `${prefix.trim()}${String(parsedNext).padStart(4, "0")}` : rules.next_bill_label
  return (
    <section className="card stack">
      <h3>Billing rules</h3>
      <div className="form">
        <Field label="Bill number prefix" value={prefix} onChange={setPrefix} placeholder="INV/26-27/" />
        <Field label="Next bill number" value={nextNumber} onChange={setNextNumber} inputMode="numeric" />
      </div>
      <p className="note">Next bill: {nextLabel}</p>
      <h3 style={{ marginTop: 18 }}>
        Highest discount each role can give <small>% off the list price; above this the bill needs the owner</small>
      </h3>
      <div className="form">
        <Field label="Owner (%)" value={ownerCap} onChange={setOwnerCap} inputMode="decimal" />
        <Field label="Manager (%)" value={managerCap} onChange={setManagerCap} inputMode="decimal" />
        <Field label="Counter (%)" value={counterCap} onChange={setCounterCap} inputMode="decimal" />
      </div>
      <div className="form" style={{ marginTop: 12 }}>
        <Field
          label="Note at the foot of every bill (optional)"
          value={footer}
          onChange={setFooter}
          placeholder="e.g. Goods once sold will not be taken back"
        />
      </div>
      <div className="row" style={{ marginTop: 16 }}>
        <button
          className="btn pri"
          type="button"
          onClick={() => {
            const nextPrefix = prefix.trim()
            if (!nextPrefix) {
              onError("Enter a bill number prefix.")
              return
            }
            if (!/^\d+$/.test(nextNumber.trim()) || Number(nextNumber) < 1) {
              onError("Enter the next bill number.")
              return
            }
            const caps = [ownerCap, managerCap, counterCap].map((value) => Number(value))
            if (caps.some((value) => Number.isNaN(value) || value < 0 || value > 50)) {
              onError("Discount limits must be between 0 and 50%.")
              return
            }
            if (caps[1] > caps[0] || caps[2] > caps[0]) {
              onError("Manager and counter limits can’t be above the owner’s.")
              return
            }
            void saveBillingRules({
              bill_prefix: nextPrefix,
              next_bill_number: Number(nextNumber),
              bill_footer: footer.trim(),
              owner_percent: ownerCap,
              manager_percent: managerCap,
              counter_percent: counterCap,
            })
              .then((saved) => onSaved(saved, saved.message ?? "Billing rules saved."))
              .catch((error: unknown) => onError(errorMessage(error, "Billing rules were not saved.")))
          }}
        >
          Save billing rules
        </button>
      </div>
    </section>
  )
}

function wholeRupee(value: string): number | null {
  const cleaned = value.replace(/[,₹\s]/g, "")
  if (cleaned && !/^\d+$/.test(cleaned)) {
    return null
  }
  return Number.parseInt(cleaned, 10) || 0
}

function LocationsPanel({
  locations,
  onChanged,
  onNotify,
  onOpening,
}: {
  locations: WorkshopLocation[]
  onChanged: () => void
  onNotify: (message: string) => void
  onOpening: (location: WorkshopLocation) => void
}) {
  const [editing, setEditing] = useState<"new" | number | null>(null)
  const current = editing === "new" ? null : locations.find((location) => location.id === editing) ?? null
  const [name, setName] = useState("")
  const [kind, setKind] = useState<"store" | "godown">("godown")
  const [address, setAddress] = useState("")
  const [km, setKm] = useState("")
  const [near, setNear] = useState<number | "">("")
  const [rent, setRent] = useState("")
  const [power, setPower] = useState("")
  const [staff, setStaff] = useState("")
  const [other, setOther] = useState("")

  useEffect(() => {
    if (editing == null) {
      return
    }
    const source = editing === "new" ? null : locations.find((location) => location.id === editing)
    setName(source?.name ?? "")
    setKind(source?.location_type ?? "godown")
    setAddress(source?.address ?? "")
    setKm(source?.distance_km && Number(source.distance_km) ? source.distance_km : "")
    setNear(source?.supplies_location_id ?? locations.find((location) => location.is_main)?.id ?? "")
    setRent(source?.rent ? String(source.rent) : "")
    setPower(source?.power ? String(source.power) : "")
    setStaff(source?.staff ? String(source.staff) : "")
    setOther(source?.other ? String(source.other) : "")
  }, [editing, locations])

  const stores = locations.filter((location) => location.location_type === "store" && location.id !== current?.id)
  const totalCost = locations.reduce((sum, location) => sum + location.rent + location.power + location.staff + location.other, 0)

  function save() {
    const costs = [wholeRupee(rent), wholeRupee(power), wholeRupee(staff), wholeRupee(other)]
    if (costs.some((value) => value == null)) {
      onNotify("Enter running costs as whole rupees a month.")
      return
    }
    const kmv = km.replace(/[\s,km]/gi, "")
    if (kmv && !/^\d+(\.\d+)?$/.test(kmv)) {
      onNotify("Enter distance in km, e.g. 6 or 2.5.")
      return
    }
    if (!name.trim()) {
      onNotify("Enter a name.")
      return
    }
    const body = {
      name: name.trim(),
      location_type: current?.is_main ? "store" : kind,
      address: address.trim(),
      distance_km: kind === "godown" ? kmv || "0" : null,
      supplies_location_id: kind === "godown" ? near || null : null,
      rent: costs[0],
      power: costs[1],
      staff: costs[2],
      other: costs[3],
    }
    const request = editing === "new" ? createLocation(body) : updateLocation(current?.id ?? 0, body)
    void request
      .then((saved) => {
        setEditing(null)
        if (saved.message) {
          onNotify(saved.message)
        }
        onChanged()
      })
      .catch((error: unknown) => onNotify(errorMessage(error, "The location was not saved.")))
  }

  return (
    <>
      {editing != null ? (
        <section className="card" style={{ marginBottom: 16 }}>
          <h3>
            {current ? `Edit ${current.name}` : "Add a store or godown"} <small>the same name is used for the Tally godown</small>
          </h3>
          <div className="form">
            <Field label="Name" value={name} onChange={setName} placeholder="e.g. Godown C, Aluva branch" />
            <div className="f">
              <label>
                Type
                <select value={current?.is_main ? "store" : kind} disabled={current?.is_main} onChange={(event) => setKind(event.target.value as "store" | "godown")}>
                  <option value="store">Store (bills customers)</option>
                  <option value="godown">Godown (holds stock only)</option>
                </select>
              </label>
            </div>
          </div>
          <div className="form" style={{ marginTop: 12 }}>
            <Field label="Address" value={address} onChange={setAddress} placeholder="Street, area, city" />
          </div>
          {(current?.is_main ? false : kind === "godown") ? (
            <div className="form" style={{ marginTop: 12 }}>
              {stores.length > 1 ? (
                <div className="f">
                  <label>
                    Supplies which store
                    <select value={near} onChange={(event) => setNear(Number(event.target.value))}>
                      {stores.map((store) => (
                        <option key={store.id} value={store.id}>
                          {store.name}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              ) : null}
              <Field
                label={`Distance to ${stores.length > 1 ? "that store" : (stores[0]?.name ?? "Shop")} (km)`}
                value={km}
                onChange={setKm}
                placeholder="e.g. 6"
                inputMode="decimal"
              />
            </div>
          ) : null}
          <h3 style={{ marginTop: 16 }}>
            Running cost <small>₹ a month; leave empty if not applicable (for example, if you own the building)</small>
          </h3>
          <div className="form">
            <Field label="Rent" value={rent} onChange={setRent} placeholder="₹ a month" inputMode="numeric" />
            <Field label="Electricity and water" value={power} onChange={setPower} placeholder="₹ a month" inputMode="numeric" />
            <Field label="Staff posted here" value={staff} onChange={setStaff} placeholder="₹ a month" inputMode="numeric" />
            <Field label="Other (security, upkeep)" value={other} onChange={setOther} placeholder="₹ a month" inputMode="numeric" />
          </div>
          <div className="row" style={{ marginTop: 14 }}>
            <button className="btn pri" type="button" onClick={save}>
              Save
            </button>
            <button className="btn ghost" type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
      <section className="card">
        <h3>
          Stores and godowns <small>{locations.length} locations · what each costs to run, and per tyre held</small>
          <span className="sp" />
          {editing == null ? (
            <button className="btn pri sm" type="button" onClick={() => setEditing("new")}>
              + Add location
            </button>
          ) : null}
        </h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th className="n">Tyres in stock</th>
                <th className="n">Stock value</th>
                <th>Running cost a month</th>
                <th className="n">Per tyre held</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {locations.map((location) => {
                const held = location.tyre_count ?? 0
                const value = location.stock_value ?? 0
                const cost = location.rent + location.power + location.staff + location.other
                const parts = [
                  ["Rent", location.rent],
                  ["Power & water", location.power],
                  ["Staff", location.staff],
                  ["Other", location.other],
                ].filter((part) => part[1])
                return (
                  <tr key={location.id}>
                    <td>
                      <b>{location.name}</b>
                      {location.is_main ? <span className="note"> · main store</span> : null}
                      {location.address ? <div className="note">{location.address}</div> : null}
                    </td>
                    <td>
                      {location.location_type === "store" ? "Store" : "Godown"}
                      {location.location_type === "godown" && location.distance_km && Number(location.distance_km) ? (
                        <div className="note">
                          {Number(Number(location.distance_km).toFixed(1))} km from {location.supplies_name ?? "Shop"}
                        </div>
                      ) : null}
                    </td>
                    <td className="n">{countLabel(held)}</td>
                    <td className="n">{stockValue(value)}</td>
                    <td>
                      <b>{cost ? inr(cost) : "—"}</b>
                      <div className="note">{parts.map((part) => `${part[0]} ${inr(Number(part[1]))}`).join(" · ")}</div>
                    </td>
                    <td className="n">{perTyreHeld(cost, held)}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <button className="btn pri sm" type="button" onClick={() => onOpening(location)}>
                        Opening stock
                      </button>{" "}
                      <button className="btn sm" type="button" onClick={() => setEditing(location.id)}>
                        Edit
                      </button>{" "}
                      {location.is_main ? null : (
                        <button
                          className="btn ghost sm"
                          type="button"
                          onClick={() => {
                            void removeLocation(location.id)
                              .then((result) => {
                                onNotify(result.message)
                                onChanged()
                              })
                              .catch((error: unknown) => onNotify(errorMessage(error, "The location was not removed.")))
                          }}
                        >
                          Remove
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={2}>All locations</td>
                <td className="n">{countLabel(locations.reduce((sum, location) => sum + (location.tyre_count ?? 0), 0))}</td>
                <td className="n">{stockValue(locations.reduce((sum, location) => sum + (location.stock_value ?? 0), 0))}</td>
                <td>
                  <b>{inr(totalCost)}</b>
                </td>
                <td className="n">
                  {perTyreHeld(
                    totalCost,
                    locations.reduce((sum, location) => sum + (location.tyre_count ?? 0), 0),
                  )}
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="note" style={{ margin: "8px 0 0" }}>
          Add each location’s address; for a godown, also how far it is from the shop. Use “Opening stock” to enter the tyres already in each location on day one; after that, stock changes only through purchases, sales and transfers. Running cost ÷ tyres held = what one tyre costs to keep there for a month. Rent is a fixed cost of holding stock: a slow tyre in a costly godown earns less than its bill margin shows. A location can be removed only when it has no stock. Stock, inward, transfers and the Tally export all use these names.
        </p>
      </section>
    </>
  )
}

function SuppliersPanel({
  suppliers,
  onChanged,
  onNotify,
}: {
  suppliers: Supplier[]
  onChanged: () => void
  onNotify: (message: string) => void
}) {
  const [editing, setEditing] = useState<"new" | number | null>(null)
  const current = editing === "new" ? null : suppliers.find((supplier) => supplier.id === editing) ?? null
  const [name, setName] = useState("")
  const [gstin, setGstin] = useState("")
  const [contact, setContact] = useState("")
  const [phone, setPhone] = useState("")
  const [email, setEmail] = useState("")
  const [credit, setCredit] = useState("30")
  const [brands, setBrands] = useState<string[]>([])
  const missingGst = suppliers.filter((supplier) => !supplier.gstin).length

  useEffect(() => {
    if (editing == null) {
      return
    }
    const source = editing === "new" ? null : suppliers.find((supplier) => supplier.id === editing)
    setName(source?.name ?? "")
    setGstin(source?.gstin ?? "")
    setContact(source?.contact ?? "")
    setPhone(source?.phone ?? "")
    setEmail(source?.email ?? "")
    setCredit(String(source?.credit_days ?? 30))
    setBrands(source?.brands ?? [])
  }, [editing, suppliers])

  return (
    <>
      {editing != null ? (
        <section className="card" style={{ marginBottom: 16 }}>
          <h3>
            {current ? "Edit supplier" : "New supplier"} <small>GSTIN is needed to claim back GST on their invoices</small>
          </h3>
          <div className="form">
            <Field label="Supplier name" value={name} onChange={setName} placeholder="e.g. MRF Ltd · Kochi Depot" />
            <Field label="GSTIN" value={gstin} onChange={setGstin} placeholder="15 characters" />
            <Field label="Contact person" value={contact} onChange={setContact} />
            <Field label="Phone" value={phone} onChange={setPhone} />
            <Field label="Email" value={email} onChange={setEmail} placeholder="orders@supplier.com" />
            <Field label="Credit days" value={credit} onChange={setCredit} inputMode="numeric" />
          </div>
          <div className="f" style={{ marginTop: 12 }}>
            <label>Brands supplied</label>
            <div className="chips">
              {BRANDS.map((brand) => (
                <button
                  key={brand.id}
                  className={brands.includes(brand.id) ? "chip on" : "chip"}
                  type="button"
                  onClick={() => setBrands((currentBrands) => (currentBrands.includes(brand.id) ? currentBrands.filter((id) => id !== brand.id) : [...currentBrands, brand.id]))}
                >
                  {brand.name}
                </button>
              ))}
            </div>
          </div>
          <div className="row" style={{ marginTop: 14 }}>
            <button
              className="btn pri"
              type="button"
              onClick={() => {
                const trimmed = name.trim()
                const gst = gstin.toUpperCase().replace(/\s/g, "")
                if (!trimmed) {
                  onNotify("Enter the supplier name.")
                  return
                }
                if (gst && !GSTIN_RE.test(gst)) {
                  onNotify("That GSTIN doesn’t look right: 15 characters, e.g. 32ABCDE1234F1Z5.")
                  return
                }
                const mail = email.trim()
                if (mail && !EMAIL_RE.test(mail)) {
                  onNotify("That email doesn’t look right.")
                  return
                }
                const days = creditDays(credit)
                if (days == null) {
                  onNotify("Enter credit days as a whole number, 0 or more.")
                  return
                }
                const body = {
                  name: trimmed,
                  gstin: gst,
                  contact: contact.trim(),
                  phone: phone.trim(),
                  email: mail,
                  credit_days: days,
                  brands,
                }
                const request = editing === "new" ? createSupplier(body) : updateSupplier(current?.id ?? 0, body)
                void request
                  .then((saved) => {
                    setEditing(null)
                    if (saved.message) {
                      onNotify(saved.message)
                    }
                    onChanged()
                  })
                  .catch((error: unknown) => onNotify(errorMessage(error, "The supplier was not saved.")))
              }}
            >
              Save supplier
            </button>
            <button className="btn ghost" type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
      <section className="card">
        <h3>
          Suppliers{" "}
          <small>
            {suppliers.length} suppliers
            {missingGst ? (
              <>
                {" "}
                · <span className="dn">{missingGst} without GSTIN</span>
              </>
            ) : null}
          </small>
          <span className="sp" />
          {editing == null ? (
            <button className="btn pri sm" type="button" onClick={() => setEditing("new")}>
              + Add supplier
            </button>
          ) : null}
        </h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Supplier</th>
                <th>GSTIN</th>
                <th>State</th>
                <th>Contact</th>
                <th>Phone</th>
                <th>Email</th>
                <th className="n">Credit days</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {suppliers.length === 0 ? (
                <tr>
                  <td className="empty" colSpan={8}>
                    No suppliers yet.
                  </td>
                </tr>
              ) : null}
              {suppliers.map((supplier) => (
                <tr key={supplier.id}>
                  <td>
                    <b>{supplier.name}</b>
                    <div className="note">
                      {supplier.brands.map((brand) => {
                        const known = BRANDS.find((item) => item.id === brand)
                        return (
                          <span key={brand}>
                            <i className="dotb" style={{ background: known?.color ?? "#999" }} />
                            {known?.name ?? brand}{" "}
                          </span>
                        )
                      })}
                    </div>
                  </td>
                  <td>{supplier.gstin || <span className="pill p-red">GSTIN missing</span>}</td>
                  <td>{supplier.home_state || "—"}</td>
                  <td>{supplier.contact || "—"}</td>
                  <td className="num">{supplier.phone || "—"}</td>
                  <td>{supplier.email || "—"}</td>
                  <td className="n">{supplier.credit_days}</td>
                  <td>
                    <button className="btn ghost sm" type="button" onClick={() => setEditing(supplier.id)}>
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note" style={{ margin: "8px 0 0" }}>
          New inward picks the supplier from this list; their invoices and payments are under Purchase invoices.
        </p>
      </section>
    </>
  )
}

function StaffPanels({
  me,
  staff,
  locations,
  discounts,
  activity,
  onChanged,
  onNotify,
  onPassword,
}: {
  me: SessionUser
  staff: StaffMember[]
  locations: WorkshopLocation[]
  discounts: DiscountLimits
  activity: ActivityItem[]
  onChanged: () => void
  onNotify: (message: string) => void
  onPassword: (notice: { name: string; mobile: string; password: string }) => void
}) {
  const [editing, setEditing] = useState<"new" | number | null>(null)
  const current = editing === "new" ? null : staff.find((person) => person.id === editing) ?? null
  const [name, setName] = useState("")
  const [mobile, setMobile] = useState("")
  const [email, setEmail] = useState("")
  const [role, setRole] = useState<SessionUser["role"]>("counter")
  const [allLocations, setAllLocations] = useState(true)
  const [locationIds, setLocationIds] = useState<number[]>([])

  useEffect(() => {
    if (editing == null) {
      return
    }
    const source = editing === "new" ? null : staff.find((person) => person.id === editing)
    setName(source?.name ?? "")
    setMobile(source?.mobile ?? "")
    setEmail(source?.email ?? "")
    setRole(source?.role ?? "counter")
    setAllLocations(source?.all_locations ?? true)
    setLocationIds(source?.location_ids ?? [])
  }, [editing, staff])

  const active = staff.filter((person) => person.is_active).length
  const ordered = [...staff].sort((left, right) => left.id - right.id)

  function worksIn(person: StaffMember): string {
    if (person.all_locations) {
      return "All locations"
    }
    const names = person.location_ids.map((id) => locations.find((location) => location.id === id)?.name ?? "").filter(Boolean)
    return names.join(", ")
  }

  return (
    <>
      {editing != null ? (
        <section className="card" style={{ marginBottom: 16 }}>
          <h3>
            {current ? `Edit ${current.name}` : "Add a user"} <small>they sign in with their mobile number and a password</small>
          </h3>
          <div className="form">
            <Field label="Name" value={name} onChange={setName} />
            <Field label="Mobile" value={mobile} onChange={setMobile} placeholder="10 digits" inputMode="tel" disabled={current != null} />
            <Field label="Email (optional)" value={email} onChange={setEmail} />
            <div className="f">
              <label>
                Role
                <select value={role} onChange={(event) => setRole(event.target.value as SessionUser["role"])}>
                  {(Object.keys(ROLE_INFO) as SessionUser["role"][]).map((key) => (
                    <option key={key} value={key}>
                      {ROLE_INFO[key].n}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>
          <div className="f" style={{ marginTop: 12 }}>
            <label>Works in</label>
            <div className="chips">
              <button className={allLocations ? "chip on" : "chip"} type="button" onClick={() => setAllLocations(true)}>
                All locations
              </button>
              {locations.map((location) => (
                <button
                  key={location.id}
                  className={!allLocations && locationIds.includes(location.id) ? "chip on" : "chip"}
                  type="button"
                  onClick={() => {
                    setAllLocations(false)
                    setLocationIds((currentIds) => {
                      const next = currentIds.includes(location.id) ? currentIds.filter((id) => id !== location.id) : [...currentIds, location.id]
                      if (next.length === 0) {
                        setAllLocations(true)
                        return []
                      }
                      return next
                    })
                  }}
                >
                  {location.name}
                </button>
              ))}
            </div>
          </div>
          <div className="row" style={{ marginTop: 14 }}>
            <button
              className="btn pri"
              type="button"
              onClick={() => {
                if (!name.trim()) {
                  onNotify("Enter the person’s name.")
                  return
                }
                const digits = loginDigits(mobile)
                if (!current && !validLoginMobile(digits)) {
                  onNotify("Enter a 10-digit mobile number starting with 6, 7, 8 or 9; it is how they sign in.")
                  return
                }
                const mail = email.trim()
                if (mail && !EMAIL_RE.test(mail)) {
                  onNotify("That email doesn’t look right.")
                  return
                }
                const body = {
                  name: name.trim(),
                  email: mail || null,
                  role,
                  all_locations: allLocations || locationIds.length === 0,
                  location_ids: allLocations ? [] : locationIds,
                }
                const request = current
                  ? updateStaff(current.id, body)
                  : createStaff({ ...body, mobile: digits })
                void request
                  .then((saved) => {
                    setEditing(null)
                    if (saved.temporary_password) {
                      onPassword({ name: saved.name, mobile: saved.mobile, password: saved.temporary_password })
                    } else {
                      onNotify(`${saved.name} saved.`)
                    }
                    onChanged()
                  })
                  .catch((error: unknown) => {
                    const message = errorMessage(error, "The user was not saved.")
                    if (message === "That mobile number is already used.") {
                      onNotify("Another user already has that mobile number.")
                      return
                    }
                    if (message === "The workshop must keep one active owner.") {
                      onNotify("There must always be at least one owner. Make someone else an owner first.")
                      return
                    }
                    onNotify(message)
                  })
              }}
            >
              {current ? "Save" : "Add user"}
            </button>
            <button className="btn ghost" type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
      <section className="card">
        <h3>
          Users <small>{active} active · only an owner can add or remove users</small>
          <span className="sp" />
          {editing == null ? (
            <button className="btn pri sm" type="button" onClick={() => setEditing("new")}>
              + Add user
            </button>
          ) : null}
        </h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Mobile</th>
                <th>Role</th>
                <th>Works in</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {ordered.map((person) => (
                <tr key={person.id}>
                  <td>
                    <b>{person.name}</b>
                    {person.id === me.id ? <span className="note"> · you</span> : null}
                    {person.email ? <div className="note">{person.email}</div> : null}
                  </td>
                  <td className="num">{person.mobile}</td>
                  <td>
                    <span className={person.role === "owner" ? "pill p-amber" : "pill p-slate"}>{ROLE_INFO[person.role].n}</span>
                  </td>
                  <td>{worksIn(person)}</td>
                  <td>{person.is_active ? <span className="pill p-blue">Active</span> : <span className="pill p-red">Switched off</span>}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="btn sm" type="button" onClick={() => setEditing(person.id)}>
                      Edit
                    </button>{" "}
                    {person.id === me.id ? null : (
                      <button
                        className="btn ghost sm"
                        type="button"
                        onClick={() => {
                          void updateStaff(person.id, { is_active: !person.is_active })
                            .then((saved) => {
                              onNotify(
                                saved.is_active
                                  ? `${saved.name} can sign in again.`
                                  : `${saved.name} can no longer sign in. Their bills and entries are kept.`,
                              )
                              onChanged()
                            })
                            .catch((error: unknown) => {
                              const message = errorMessage(error, "That person was not changed.")
                              if (message === "The workshop must keep one active owner.") {
                                onNotify("There must always be at least one active owner.")
                                return
                              }
                              onNotify(message)
                            })
                        }}
                      >
                        {person.is_active ? "Switch off" : "Switch on"}
                      </button>
                    )}{" "}
                    {person.id === me.id ? null : (
                      <button
                        className="btn ghost sm"
                        type="button"
                        onClick={() => {
                          void resetStaffPassword(person.id)
                            .then((saved) => {
                              if (saved.temporary_password) {
                                onPassword({ name: saved.name, mobile: saved.mobile, password: saved.temporary_password })
                              }
                              onChanged()
                            })
                            .catch((error: unknown) => onNotify(errorMessage(error, "The password was not reset.")))
                        }}
                      >
                        Reset password
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note" style={{ margin: "8px 0 0" }}>
          Switching a user off stops their login and keeps every bill and entry they made. There is always at least one active owner; a second owner (a partner) is allowed.
        </p>
      </section>
      <section className="card stack">
        <h3>What each role can do</h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Role</th>
                <th>Can</th>
                <th>Can't</th>
                <th className="n">Discount limit</th>
              </tr>
            </thead>
            <tbody>
              {(Object.keys(ROLE_INFO) as SessionUser["role"][]).map((key) => (
                <tr key={key}>
                  <td>
                    <b>{ROLE_INFO[key].n}</b>
                  </td>
                  <td>{ROLE_INFO[key].can}</td>
                  <td className="note">{ROLE_INFO[key].not}</td>
                  <td className="n">
                    {percentLabel(
                      key === "owner"
                        ? discounts.owner_percent
                        : key === "manager"
                          ? discounts.manager_percent
                          : key === "counter"
                            ? discounts.counter_percent
                            : discounts.accounts_percent,
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card stack">
        <h3>
          Activity log <small>who did what · kept for the owner</small>
        </h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>When</th>
                <th>Who</th>
                <th>What</th>
              </tr>
            </thead>
            <tbody>
              {activity.length === 0 ? (
                <tr>
                  <td className="empty" colSpan={3}>
                    Nothing yet.
                  </td>
                </tr>
              ) : (
                activity.map((item) => (
                  <tr key={item.id}>
                    <td className="num" style={{ whiteSpace: "nowrap" }}>
                      {whenLabel(item.created_at)}
                    </td>
                    <td>
                      <b>{item.actor_name ?? "—"}</b>
                      <div className="note">{item.actor_role ? ROLE_INFO[item.actor_role as SessionUser["role"]]?.n ?? item.actor_role : ""}</div>
                    </td>
                    <td>{activityWhat(item)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}

const WIZARD_STEPS = ["Business", "Owner", "Stores & godowns", "GST filing"]

function Wizard({
  profile,
  ownerName,
  ownerMobile,
  ownerEmail,
  shopName,
  godowns,
  onClose,
  onSaved,
  onError,
}: {
  profile: BusinessProfile
  ownerName: string
  ownerMobile: string
  ownerEmail: string
  shopName: string
  godowns: string[]
  onClose: () => void
  onSaved: (message: string) => void
  onError: (message: string) => void
}) {
  const [step, setStep] = useState(0)
  const [trade, setTrade] = useState(profile.trade_name)
  const [legal, setLegal] = useState(profile.legal_name)
  const [gstin, setGstin] = useState(profile.gstin)
  const [phone, setPhone] = useState(profile.phone)
  const [address, setAddress] = useState(profile.address === "Shop address, City, PIN" ? "" : profile.address)
  const [owner, setOwner] = useState(ownerName)
  const [mobile, setMobile] = useState(ownerMobile)
  const [email, setEmail] = useState(ownerEmail)
  const [shop, setShop] = useState(shopName)
  const [lines, setLines] = useState(godowns.join("\n"))
  const [filing, setFiling] = useState(profile.gst_filing)
  const [caName, setCaName] = useState(profile.ca_name)
  const [caEmail, setCaEmail] = useState(profile.ca_email)

  function next() {
    if (step === 0) {
      if (!trade.trim()) {
        onError("Enter the shop name.")
        return
      }
      if (!GSTIN_RE.test(gstin.toUpperCase().replace(/\s/g, ""))) {
        onError("That GSTIN doesn’t look right: 15 characters, e.g. 32ABCDE1234F1Z5.")
        return
      }
      if (!address.trim()) {
        onError("Enter the shop address; it goes on every bill.")
        return
      }
    }
    if (step === 1) {
      if (!owner.trim()) {
        onError("Enter the owner’s name.")
        return
      }
      const digits = loginDigits(mobile)
      if (!validLoginMobile(digits)) {
        onError("Enter a 10-digit mobile number starting with 6, 7, 8 or 9; it is used to sign in.")
        return
      }
      const ownerMail = email.trim()
      if (ownerMail && !EMAIL_RE.test(ownerMail)) {
        onError("That email doesn’t look right.")
        return
      }
    }
    if (step < 3) {
      setStep(step + 1)
      return
    }
    const caMail = caEmail.trim()
    if (caMail && !EMAIL_RE.test(caMail)) {
      onError("That email doesn’t look right.")
      return
    }
    void finishWizard({
      trade_name: trade.trim(),
      legal_name: legal.trim(),
      gstin: gstin.toUpperCase().replace(/\s/g, ""),
      phone: phone.trim(),
      address: address.trim(),
      owner_name: owner.trim(),
      owner_mobile: loginDigits(mobile),
      owner_email: email.trim(),
      shop_name: shop.trim(),
      godown_names: lines.split("\n"),
      gst_filing: filing,
      ca_name: caName.trim(),
      ca_email: caMail,
    })
      .then((saved) => onSaved(saved.message ?? "Setup saved."))
      .catch((error: unknown) => onError(errorMessage(error, "Setup was not saved.")))
  }

  return (
    <div className="modal">
      <div className="box" role="dialog" aria-labelledby="wizard-title">
        <div className="row" style={{ marginBottom: 6 }}>
          <div>
            <div className="lbl">
              Set up your shop · step {step + 1} of {WIZARD_STEPS.length}
            </div>
            <h2 id="wizard-title" style={{ margin: "2px 0 0", fontFamily: "var(--font-display)" }}>
              {WIZARD_STEPS[step]}
            </h2>
          </div>
          <span className="sp" />
          <button className="btn ghost sm" type="button" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="wzsteps">
          {WIZARD_STEPS.map((label, index) => (
            <span key={label} className={index < step ? "done" : index === step ? "on" : undefined}>
              {index + 1}. {label}
            </span>
          ))}
        </div>
        {step === 0 ? (
          <>
            <div className="form">
              <Field label="Trade name (on the bill)" value={trade} onChange={setTrade} />
              <Field label="Legal name (as on GST)" value={legal} onChange={setLegal} />
              <Field label="GSTIN" value={gstin} onChange={setGstin} placeholder="15 characters" />
              <Field label="Shop phone" value={phone} onChange={setPhone} />
            </div>
            <div className="form" style={{ marginTop: 12 }}>
              <div className="f">
                <label>
                  Shop address
                  <textarea rows={2} value={address} onChange={(event) => setAddress(event.target.value)} />
                </label>
              </div>
            </div>
          </>
        ) : null}
        {step === 1 ? (
          <>
            <p className="note" style={{ margin: "0 0 10px" }}>
              The owner is the admin: the only person who can change settings and add or remove staff.
            </p>
            <div className="form">
              <Field label="Owner name" value={owner} onChange={setOwner} />
              <Field label="Mobile (for login)" value={mobile} onChange={setMobile} placeholder="10 digits" inputMode="tel" />
              <Field label="Email" value={email} onChange={setEmail} />
            </div>
          </>
        ) : null}
        {step === 2 ? (
          <>
            <div className="form">
              <Field label="Main store name" value={shop} onChange={setShop} placeholder="e.g. Shop" />
              <div className="f">
                <label>
                  Godowns (one per line; leave empty if none)
                  <textarea rows={4} value={lines} onChange={(event) => setLines(event.target.value)} />
                </label>
              </div>
            </div>
            <p className="note" style={{ margin: "8px 0 0" }}>
              Rent and running cost of each location can be added under Settings → Stores & godowns.
            </p>
          </>
        ) : null}
        {step === 3 ? (
          <>
            <div className="f">
              <label>You file GST</label>
              <div className="seg big">
                {(["Monthly", "Quarterly"] as const).map((choice) => (
                  <button key={choice} className={filing === choice ? "on" : undefined} type="button" onClick={() => setFiling(choice)}>
                    {choice}
                  </button>
                ))}
              </div>
            </div>
            <div className="form" style={{ marginTop: 12 }}>
              <Field label="CA name (optional)" value={caName} onChange={setCaName} />
              <Field label="CA email (optional)" value={caEmail} onChange={setCaEmail} />
            </div>
            <p className="note" style={{ margin: "8px 0 0" }}>
              Staff, opening stock, price lists, suppliers, rent of each location and your logo can be added any time from the dashboard checklist.
            </p>
          </>
        ) : null}
        <div className="row" style={{ marginTop: 18 }}>
          {step ? (
            <button className="btn" type="button" onClick={() => setStep(step - 1)}>
              Back
            </button>
          ) : null}
          <span className="sp" />
          <button className="btn pri" type="button" onClick={next}>
            {step === 3 ? "Finish setup" : "Next"}
          </button>
        </div>
      </div>
    </div>
  )
}
