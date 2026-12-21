import { Children, isValidElement, useEffect, useState, type ReactNode } from "react"
import { Link, useSearchParams } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchDemoMode } from "../../services/demo"
import {
  addProductDiscount,
  confirmProductImport,
  createProduct,
  createScheme,
  previewProductImport,
  fetchCatalogue,
  removeProductDiscount,
  saveDiscounts,
  savePriceList,
  saveServices,
  updateGst,
  updatePrices,
  updateProductDiscount,
} from "../../services/products"
import type { Catalogue, DiscountItem, ProductItem, Subtab } from "../../types/products"
import { errorMessage } from "../../utils/errors"
import { SIZE_CHIPS, SIZE_GROUPS, SPEED_RATINGS, fileNotice, heat, percent, productsInSize, readPriceCsv, rupees } from "./productsView"

const TABS: { id: Subtab; label: string }[] = [
  { id: "grid", label: "Price grid" },
  { id: "pl", label: "Price lists" },
  { id: "sch", label: "Schemes" },
  { id: "prod", label: "Products" },
  { id: "gst", label: "GST rates" },
]

export function ProductsPage() {
  useDocumentTitle("Products, Price & Schemes")
  const [demoMode, setDemoMode] = useState(false)
  const [catalogue, setCatalogue] = useState<Catalogue | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [denied, setDenied] = useState(false)
  const [searchParams] = useSearchParams()
  const requestedTab = searchParams.get("tab")
  const [tab, setTab] = useState<Subtab>(
    requestedTab === "pl" || requestedTab === "sch" || requestedTab === "prod" || requestedTab === "gst" ? requestedTab : "grid",
  )
  const [toast, setToast] = useState<string | null>(null)
  const [size, setSize] = useState("185/65 R15")
  const [brand, setBrand] = useState("MRF")
  const [listBrand, setListBrand] = useState("MRF")

  function apply(next: Catalogue) {
    setCatalogue(next)
    setProblem(null)
    if (next.message) {
      setToast(next.message)
    }
  }

  useEffect(() => {
    let cancelled = false
    fetchDemoMode()
      .then((enabled) => {
        if (!cancelled) {
          setDemoMode(enabled)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDemoMode(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    fetchCatalogue()
      .then((next) => {
        if (!controller.signal.aborted) {
          setCatalogue(next)
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return
        }
        const message = errorMessage(error, "The catalogue could not be loaded.")
        if (message === "You can't open this.") {
          setDenied(true)
        }
        setProblem(message)
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!toast) {
      return
    }
    const timer = window.setTimeout(() => setToast(null), 4200)
    return () => window.clearTimeout(timer)
  }, [toast])

  async function run(action: () => Promise<Catalogue>) {
    try {
      apply(await action())
    } catch (error: unknown) {
      const message = errorMessage(error, "That could not be saved.")
      setProblem(message)
      setToast(message)
    }
  }

  return (
    <div className="settings">
      {problem && !catalogue ? (
        <div className="card">
          <p>{denied ? "Products, Price & Schemes is not on this role." : problem}</p>
          {denied || demoMode ? null : (
            <p className="note">
              <Link to="/settings">Sign in from Settings</Link> if this workshop is locked.
            </p>
          )}
        </div>
      ) : null}
      {!catalogue && !problem ? <div className="card">Loading the catalogue…</div> : null}
      {catalogue ? (
        <>
          <div className="subtabs" role="tablist">
            {TABS.map((item) => (
              <button key={item.id} type="button" className={tab === item.id ? "on" : undefined} onClick={() => setTab(item.id)}>
                {item.label}
                {item.id === "sch" && catalogue.running_schemes > 0 ? <span className="ct">{catalogue.running_schemes}</span> : null}
                {item.id === "prod" ? <span className="ct">{catalogue.products.length}</span> : null}
              </button>
            ))}
          </div>
          {problem ? <p className="note">{problem}</p> : null}
          {tab === "grid" ? <PriceGrid catalogue={catalogue} size={size} onSize={setSize} onOpen={(next, code) => { setTab(next); if (next === "pl") setListBrand(code); else setBrand(code) }} /> : null}
          {tab === "pl" ? (
            <PriceLists
              catalogue={catalogue}
              brand={listBrand}
              onBrand={setListBrand}
              onSave={(productId, body) => run(() => updatePrices(productId, body))}
              onServices={(services, rule) => run(() => saveServices(services, rule))}
              onList={(body) => run(() => savePriceList(listBrand, body))}
              onNotice={(message) => setToast(message)}
            />
          ) : null}
          {tab === "sch" ? (
            <Schemes
              catalogue={catalogue}
              brand={brand}
              onBrand={setBrand}
              onSaveDiscounts={(rows) => run(() => saveDiscounts(brand, rows))}
              onAddDiscount={(body) => run(() => addProductDiscount(body))}
              onRemove={(id) => run(() => removeProductDiscount(id))}
              onEditDiscount={(id, body) => run(() => updateProductDiscount(id, body))}
              onIncentive={(id, body) => run(() => updatePrices(id, body))}
              onScheme={(body) => run(() => createScheme(body))}
            />
          ) : null}
          {tab === "prod" ? <Products catalogue={catalogue} onCreate={(body) => run(() => createProduct(body))} onImported={(next) => apply(next)} /> : null}
          {tab === "gst" ? <GstRates catalogue={catalogue} onSave={(code, body) => run(() => updateGst(code, body))} /> : null}
        </>
      ) : null}
      {toast ? <div className="toast" role="status">{toast}</div> : null}
    </div>
  )
}

function PriceGrid({
  catalogue,
  size,
  onSize,
  onOpen,
}: {
  catalogue: Catalogue
  size: string
  onSize: (size: string) => void
  onOpen: (tab: Subtab, brand: string) => void
}) {
  const rows = productsInSize(catalogue.products, size)
  const prices = rows.flatMap((row) => (row.selling == null ? [] : [row.selling]))
  const low = prices.length ? Math.min(...prices) : 0
  const high = prices.length ? Math.max(...prices) : 0
  const best = rows[0]
  const stockiest = rows.slice().sort((left, right) => right.stock - left.stock)[0]
  const margins = catalogue.products.flatMap((row) => (row.cost ? [row.cost.true_margin_pct] : []))
  const marginLow = margins.length ? Math.min(...margins) : 0
  const marginHigh = margins.length ? Math.max(...margins) : 0
  const known = catalogue.sizes.map((row) => row.label)
  return (
    <>
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row">
          <div className="f" style={{ width: 200 }}>
            <label htmlFor="pg-size">Tyre size</label>
            <select id="pg-size" value={known.includes(size) ? size : ""} onChange={(event) => onSize(event.target.value)}>
              {known.length === 0 ? <option value="">No sizes yet</option> : null}
              {known.map((label) => (
                <option key={label} value={label}>{label}</option>
              ))}
            </select>
          </div>
          <div className="chips" style={{ marginTop: 18 }}>
            {SIZE_CHIPS.map((label) => (
              <button key={label} type="button" className={label === size ? "chip on" : "chip"} onClick={() => onSize(label)}>
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div className="kpis">
        <div className="kpi"><div className="lbl">Brands in {size}</div><div className="v">{rows.length}</div><div className="s">with a price on file</div></div>
        <div className="kpi"><div className="lbl">Selling price range</div><div className="v">{rows.length ? `${rupees(low)} – ${rupees(high)}` : "—"}</div><div className="s">ex-GST, per tyre</div></div>
        {catalogue.see_margin ? (
          <div className="kpi"><div className="lbl">Highest earning</div><div className="v">{best ? best.brand_name : "—"}</div><div className="s">{best?.cost ? `${rupees(best.cost.true_margin)} a tyre after all discounts` : "no margin on file"}</div></div>
        ) : null}
        <div className="kpi"><div className="lbl">Most stock</div><div className="v">{stockiest ? stockiest.brand_name : "—"}</div><div className="s">{stockiest ? `${stockiest.stock} tyres on hand` : "no stock lots yet"}</div></div>
      </div>
      <div className="card">
        <h3>Price grid · {size} <small>all brands in this size · ex-GST · prices are changed in Price lists, discounts in Schemes</small></h3>
        <div className="tw">
          <table className="pg">
            <thead>
              <tr>
                <th>Brand</th>
                {catalogue.see_cost ? <th className="n hm">Invoice</th> : null}
                {catalogue.see_cost ? <th className="n">On bill</th> : null}
                {catalogue.see_cost ? <th className="n">NLC on bill</th> : null}
                {catalogue.see_cost ? <th className="n">Off bill</th> : null}
                {catalogue.see_cost ? <th className="n">True NLC</th> : null}
                <th className="n">Selling price</th>
                {catalogue.see_margin ? <th className="n">Margin today</th> : null}
                {catalogue.see_margin ? <th>True margin</th> : null}
                <th className="n">Stock</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <span className="dotb" style={{ background: row.color }} />
                    <b>{row.brand_name}</b>
                    <div className="note" style={{ marginLeft: 34 }}>{row.pattern} · {row.load_index}{row.speed_rating}</div>
                    <div className="note" style={{ marginLeft: 34 }}>
                      <button type="button" className="lnk" onClick={() => onOpen("pl", row.brand_code)}>price list</button>
                      {" · "}
                      <button type="button" className="lnk" onClick={() => onOpen("sch", row.brand_code)}>schemes</button>
                    </div>
                  </td>
                  {catalogue.see_cost && row.cost && row.invoice !== undefined && row.rsp !== undefined ? (
                    <>
                      <td className="n hm">{rupees(row.invoice)}<div className="note">RSP {rupees(row.rsp)}</div></td>
                      <td className="n" title={tip(row.cost.on_parts)}><span style={{ color: "var(--accent)", fontWeight: 600 }}>−{rupees(row.cost.on_amount)}</span><div className="note">{row.invoice ? percent(row.cost.on_amount / row.invoice) : "—"}</div></td>
                      <td className="n"><b>{rupees(row.cost.bill)}</b><div className="note">paid now</div></td>
                      <td className="n" title={tip(row.cost.off_parts)}><span style={{ color: "var(--purple)", fontWeight: 600 }}>−{rupees(row.cost.off_amount)}</span><div className="note">{row.cost.off_amount ? "credit notes" : "—"}</div></td>
                      <td className="n"><b>{rupees(row.cost.true_nlc)}</b></td>
                    </>
                  ) : null}
                  <td className="n"><b>{rupees(row.selling)}</b></td>
                  {catalogue.see_margin && row.cost ? (
                    <>
                      <td className="n">{rupees(row.cost.margin_today)}<div className="note">{percent(row.cost.margin_today_pct)}</div></td>
                      <td>
                        <b className="num">{rupees(row.cost.true_margin)}</b>{" "}
                        <span className="pill" style={{ background: heat(row.cost.true_margin_pct, 0.08, 0.22), color: "var(--fg)" }}>{percent(row.cost.true_margin_pct)}</span>
                        <div className="note">{row.cost.true_margin > 0 ? `${percent(row.cost.off_amount / row.cost.true_margin, 0)} of it comes after the bill` : ""}</div>
                      </td>
                    </>
                  ) : null}
                  <td className="n">{row.stock || <span className="dn">0</span>}<div className="note">{row.sold_90} sold 90 d</div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {rows.length === 0 ? <div className="note" style={{ padding: 12 }}>No products in this size yet. Add one under Products.</div> : null}
        {catalogue.see_cost ? <p className="note">On bill lowers the invoice you pay now; off bill comes back later as credit notes. Margin today = selling price − NLC on bill; true margin = selling price − true NLC. Scheme target payouts are not included. Stock is the unsold quantity of posted lots. Sold in 90 days counts tyres on saved bills.</p> : null}
      </div>
      {catalogue.see_margin && known.length > 0 ? (
        <div className="card" style={{ marginTop: 18 }}>
          <h3>True margin across all sizes <small>click a size to compare it above</small></h3>
          <div className="tw">
            <table className="heat">
              <thead>
                <tr>
                  <th>Size</th>
                  {catalogue.brands.map((item) => <th key={item.code} className="n">{item.name}</th>)}
                </tr>
              </thead>
              <tbody>
                {known.map((label) => (
                  <tr key={label} className={label === size ? "click cur" : "click"} onClick={() => onSize(label)}>
                    <td><b>{label}</b></td>
                    {catalogue.brands.map((item) => {
                      const match = catalogue.products.find((product) => product.brand_code === item.code && product.size === label)
                      if (!match?.cost) {
                        return <td key={item.code} className="n sub">—</td>
                      }
                      return <td key={item.code} className="n"><span className="hc" style={{ background: heat(match.cost.true_margin_pct, marginLow, marginHigh) }}>{percent(match.cost.true_margin_pct)}</span></td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </>
  )
}

function tip(parts: { label: string; amount: number }[]): string {
  return parts.length ? parts.map((part) => `${part.label} ${rupees(part.amount)}`).join(" · ") : "none"
}

function PriceLists({
  catalogue,
  brand,
  onBrand,
  onSave,
  onServices,
  onList,
  onNotice,
}: {
  catalogue: Catalogue
  brand: string
  onBrand: (code: string) => void
  onSave: (productId: number, body: { invoice?: number; rsp?: number; selling?: number; basic_dealer_price?: number; mrp?: number }) => void
  onServices: (services: Catalogue["services"], rule: Catalogue["free_rule"]) => void
  onList: (body: { effective_on: string; file_name: string; rows: { product_id: number; invoice?: number | null; rsp?: number | null; selling?: number | null; basic_dealer_price?: number | null; mrp?: number | null }[] }) => void
  onNotice: (message: string) => void
}) {
  const chosen = catalogue.brands.find((item) => item.code === brand) ?? catalogue.brands[0]
  const versions = catalogue.versions.filter((row) => row.brand_code === chosen?.code)
  const products = catalogue.products.filter((row) => row.brand_code === chosen?.code).slice().sort((left, right) => left.size.localeCompare(right.size))
  const change = catalogue.price_changes.find((row) => row.brand_code === chosen?.code)
  const nextVersion = Math.max(0, ...versions.map((row) => row.version)) + 1
  const [showAll, setShowAll] = useState(false)
  const [effective, setEffective] = useState("")
  const [fileName, setFileName] = useState("Entered in the shop")
  const [review, setReview] = useState<{ product_id: number; size: string; pattern: string; invoice: number | null; rsp: number | null; selling: number | null }[] | null>(null)
  const priceRows = () => products.map((row) => ({
    product_id: row.id,
    invoice: row.invoice ?? null,
    rsp: row.rsp ?? null,
    selling: row.selling ?? null,
    basic_dealer_price: row.basic_dealer_price ?? null,
    mrp: row.mrp ?? null,
  }))
  const shown = showAll ? products : products.slice(0, 12)
  return (
    <>
      <div className="kpis">
        {catalogue.brands.map((item) => {
          const version = catalogue.versions.find((row) => row.brand_code === item.code && row.current)
          return (
            <button key={item.code} type="button" className="kpi" style={item.code === chosen?.code ? { borderColor: "var(--accent)" } : undefined} onClick={() => onBrand(item.code)}>
              <div className="lbl"><span className="dotb" style={{ background: item.color }} />{item.name}</div>
              <div className="v">{version ? `v${version.version}` : "—"}</div>
              <div className="s">{version ? `From ${version.effective_on} · ${version.months_old} months old` : "No list yet"}</div>
            </button>
          )
        })}
      </div>
      <div className="g2">
        <div className="card">
          <h3>Upload new {chosen?.name} price list</h3>
          <div className="drop">
            <div>{fileNotice()} The checked list is saved as v{nextVersion} with an effective date.</div>
            <label className="btn">
              Choose file
              <input
                type="file"
                id="pl-file"
                accept=".pdf,.xlsx,.xls,.csv,image/*"
                hidden
                onChange={(event) => {
                  const file = event.target.files?.[0]
                  event.target.value = ""
                  if (!file) {
                    return
                  }
                  if (!file.name.toLowerCase().endsWith(".csv")) {
                    onNotice("This file cannot be read here. Edit the prices in the table, then save them as the next version.")
                    return
                  }
                  void file.text().then((text) => {
                    const parsed = readPriceCsv(text)
                    if (parsed.error) {
                      onNotice(parsed.error)
                      return
                    }
                    const rows = parsed.rows.flatMap((draft) => {
                      const match = products.find((row) => row.size === draft.size && row.pattern.toLowerCase() === draft.pattern.toLowerCase())
                      if (!match || match.invoice === undefined || match.rsp === undefined) {
                        return []
                      }
                      return [{ product_id: match.id, size: match.size, pattern: match.pattern, invoice: draft.invoice, rsp: draft.rsp, selling: draft.selling }]
                    })
                    if (rows.length !== parsed.rows.length || rows.length !== products.length) {
                      onNotice("The CSV must match every product on this brand’s price list. Nothing was saved.")
                      return
                    }
                    setFileName(file.name)
                    setReview(rows)
                  })
                }}
              />
            </label>
            {catalogue.can_change_prices ? (
              <div className="form" style={{ marginTop: 12 }}>
                <Field label="Effective date"><input id="pl-eff" type="date" value={effective} onChange={(event) => setEffective(event.target.value)} /></Field>
                <div className="f"><label>&nbsp;</label><button type="button" className="btn pri" onClick={() => {
                  if (!effective) {
                    onNotice("Enter the effective date.")
                    return
                  }
                  const rows = review
                    ? review.map((row) => ({ product_id: row.product_id, invoice: row.invoice, rsp: row.rsp, selling: row.selling }))
                    : priceRows()
                  onList({ effective_on: effective, file_name: fileName, rows })
                  setReview(null)
                }}>Save as v{nextVersion}</button></div>
              </div>
            ) : null}
            {review ? (
              <div className="tw" style={{ marginTop: 12 }}>
                <table>
                  <thead><tr><th>Size</th><th>Pattern</th><th className="n">Invoice</th><th className="n">RSP</th><th className="n">Selling price</th></tr></thead>
                  <tbody>
                    {review.map((row) => (
                      <tr key={row.product_id}><td>{row.size}</td><td>{row.pattern}</td><td className="n">{rupees(row.invoice)}</td><td className="n">{rupees(row.rsp)}</td><td className="n">{rupees(row.selling)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        </div>
        <div className="card">
          <h3>Versions</h3>
          {versions.length === 0 ? <div className="empty">No price list yet. The first product you add starts v1, entered in the shop.</div> : (
            <div className="tw">
              <table>
                <thead><tr><th>Version</th><th>Effective</th><th>File</th><th>Approved by</th></tr></thead>
                <tbody>
                  {versions.slice().reverse().map((row) => (
                    <tr key={row.version}>
                      <td>v{row.version}{row.current ? <span className="pill p-blue"> Current</span> : null}</td>
                      <td>{row.effective_on}</td>
                      <td className="sub">{row.file_name}</td>
                      <td>{row.approved_by}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>{chosen?.name} prices now <small>{products.length} products · ex-GST · edit a box and the price grid updates</small></h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Size</th><th>Pattern</th>
                {catalogue.see_cost ? <th className="n">Basic / dealer</th> : null}
                {catalogue.see_cost ? <th className="n">Invoice</th> : null}
                {catalogue.see_cost ? <th className="n">RSP</th> : null}
                {catalogue.see_cost ? <th className="n">MRP</th> : null}
                <th className="n">Selling price</th>
                {catalogue.see_margin ? <th className="n">True margin</th> : null}
              </tr>
            </thead>
            <tbody>
              {shown.map((row) => (
                <PriceRow key={row.id} product={row} editable={catalogue.can_change_prices} seeCost={catalogue.see_cost} seeMargin={catalogue.see_margin} onSave={onSave} />
              ))}
            </tbody>
          </table>
        </div>
        {products.length > 12 ? <button type="button" className="btn ghost sm" style={{ marginTop: 8 }} onClick={() => setShowAll((open) => !open)}>{showAll ? "Show fewer" : `Show all ${products.length}`}</button> : null}
        {products.length === 0 ? <div className="empty">No {chosen?.name} products yet.</div> : null}
      </div>
      {change && catalogue.see_cost ? (
        <div className="card" style={{ marginTop: 16 }}>
          <h3>What changed: v{change.from_version} → v{change.to_version} <small>from {change.effective_on}</small></h3>
          <div className="tw">
            <table>
              <thead><tr><th>Size</th><th className="n">Old invoice</th><th className="n">New invoice</th><th className="n">Change</th><th className="n">Old RSP</th><th className="n">New RSP</th></tr></thead>
              <tbody>
                {change.rows.map((row) => (
                  <tr key={`${row.size}-${row.pattern}`}>
                    <td>{row.size}</td>
                    <td className="n">{rupees(row.old_invoice)}</td>
                    <td className="n">{rupees(row.new_invoice)}</td>
                    <td className={`n ${row.change_pct > 0 ? "dn" : "up"}`}>{row.change_pct >= 0 ? "+" : ""}{percent(row.change_pct)}</td>
                    <td className="n">{rupees(row.old_rsp)}</td>
                    <td className="n">{rupees(row.new_rsp)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="card" style={{ marginTop: 16 }}>
          <div className="empty">{versions.length < 2 ? "Only one version so far. The next upload shows old and new prices side by side." : catalogue.see_cost ? "The earlier list has no stored prices, so old and new cannot be compared." : "Invoice and RSP changes are shown to roles that can see cost."}</div>
        </div>
      )}
      <h2 className="sec">Service price list <small>rates by car type and the free-service rule</small></h2>
      <ServicePrices catalogue={catalogue} onSave={onServices} />
    </>
  )
}

function PriceRow({
  product,
  editable,
  seeCost,
  seeMargin,
  onSave,
}: {
  product: ProductItem
  editable: boolean
  seeCost: boolean
  seeMargin: boolean
  onSave: (productId: number, body: { invoice?: number; rsp?: number; selling?: number; basic_dealer_price?: number; mrp?: number }) => void
}) {
  return (
    <tr>
      <td><b>{product.size}</b></td>
      <td className="sub">{product.pattern}</td>
      {seeCost ? <td className="n"><MoneyBox value={product.basic_dealer_price ?? null} editable={editable} label={`Basic price ${product.size}`} onCommit={(value) => onSave(product.id, { basic_dealer_price: value })} /></td> : null}
      {seeCost ? <td className="n"><MoneyBox value={product.invoice ?? null} editable={editable} label={`Invoice ${product.size}`} onCommit={(value) => onSave(product.id, { invoice: value })} /></td> : null}
      {seeCost ? <td className="n"><MoneyBox value={product.rsp ?? null} editable={editable} label={`RSP ${product.size}`} onCommit={(value) => onSave(product.id, { rsp: value })} /></td> : null}
      {seeCost ? <td className="n">{!editable && product.mrp == null ? "Not available" : <MoneyBox value={product.mrp ?? null} editable={editable} label={`MRP ${product.size}`} onCommit={(value) => onSave(product.id, { mrp: value })} />}</td> : null}
      <td className="n"><MoneyBox value={product.selling} editable={editable} label={`Selling price ${product.size}`} onCommit={(value) => onSave(product.id, { selling: value })} /></td>
      {seeMargin ? <td className="n">{product.cost ? percent(product.cost.true_margin_pct) : "—"}</td> : null}
    </tr>
  )
}

function MoneyBox({ value, editable, label, onCommit }: { value: number | null; editable: boolean; label: string; onCommit: (value: number) => void }) {
  const [text, setText] = useState<string | null>(null)
  if (!editable) {
    return <>{rupees(value)}</>
  }
  const shown = text ?? (value == null ? "" : String(value))
  return (
    <input
      className="cell n"
      aria-label={label}
      inputMode="decimal"
      value={shown}
      onChange={(event) => setText(event.target.value)}
      onBlur={() => {
        const next = Number(shown)
        setText(null)
        if (Number.isFinite(next) && next >= 0 && next !== value) {
          onCommit(next)
        }
      }}
    />
  )
}

function ServicePrices({ catalogue, onSave }: { catalogue: Catalogue; onSave: (services: Catalogue["services"], rule: Catalogue["free_rule"]) => void }) {
  const editable = catalogue.can_change_prices
  function updateService(name: string, field: "flat_price" | "hatch" | "sedan" | "muv" | "suv", raw: string) {
    const amount = Number(raw)
    if (!Number.isFinite(amount) || amount < 0) {
      return
    }
    onSave(catalogue.services.map((row) => (row.name === name ? { ...row, [field]: amount } : row)), catalogue.free_rule)
  }
  return (
    <div className="g2">
      <div className="card">
        <h3>Service price list <small>fixed rates · bills and job cards take the price from here</small></h3>
        <div className="tw">
          <table>
            <thead><tr><th>Service</th><th>Charged</th><th className="n">Hatchback</th><th className="n">Sedan</th><th className="n">MUV</th><th className="n">SUV</th></tr></thead>
            <tbody>
              {catalogue.services.map((row) => (
                <tr key={row.name}>
                  <td><b>{row.name}</b></td>
                  <td className="sub">{row.unit}</td>
                  {row.by_class ? (
                    (["hatch", "sedan", "muv", "suv"] as const).map((field) => (
                      <td key={field} className="n">
                        <input className="cell n" aria-label={`${row.name} ${field}`} defaultValue={row[field]} disabled={!editable} onBlur={(event) => updateService(row.name, field, event.target.value)} />
                      </td>
                    ))
                  ) : (
                    <td className="n" colSpan={4}>
                      <input className="cell n" aria-label={row.name} defaultValue={row.flat_price} disabled={!editable} onBlur={(event) => updateService(row.name, "flat_price", event.target.value)} />
                      <span className="note"> all vehicles</span>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">Prices before GST. A change applies to bills from today; old bills keep the price they were billed at.</p>
      </div>
      <div className="card">
        <h3>Free service rule</h3>
        <div className="f">
          <label htmlFor="fr-min">When a bill has at least</label>
          <select
            id="fr-min"
            value={String(catalogue.free_rule.min_tyres)}
            disabled={!editable}
            onChange={(event) => onSave(catalogue.services, { ...catalogue.free_rule, min_tyres: Number(event.target.value) })}
          >
            <option value="2">2</option>
            <option value="4">4</option>
            <option value="5">5</option>
          </select>
        </div>
        <div className="f" style={{ marginTop: 10 }}>
          <label>…these are free</label>
          <div className="chips">
            {catalogue.services.map((row) => {
              const on = catalogue.free_rule.services.includes(row.name)
              return (
                <button
                  key={row.name}
                  type="button"
                  className={on ? "chip on" : "chip"}
                  disabled={!editable}
                  onClick={() => {
                    const services = on
                      ? catalogue.free_rule.services.filter((name) => name !== row.name)
                      : [...catalogue.free_rule.services, row.name]
                    onSave(catalogue.services, { ...catalogue.free_rule, services })
                  }}
                >
                  {row.name}
                </button>
              )
            })}
          </div>
        </div>
        <div className="f" style={{ marginTop: 12 }}>
          <label htmlFor="fr-days">Free follow-up window after the purchase (days)</label>
          <input
            id="fr-days"
            inputMode="numeric"
            defaultValue={catalogue.free_rule.follow_up_days}
            disabled={!editable}
            onBlur={(event) => {
              const days = Number(event.target.value)
              if (Number.isInteger(days) && days >= 0) {
                onSave(catalogue.services, { ...catalogue.free_rule, follow_up_days: days })
              }
            }}
          />
        </div>
        <p className="note">On the purchase bill these services are free. After that, each one is free once more within the window, on a service bill. The service bill checks this automatically.</p>
        <p className="note" style={{ marginTop: 10 }}>Free services still show on the bill at ₹0, with their price-list value recorded, so you can see how much is given away.</p>
      </div>
    </div>
  )
}

function Schemes({
  catalogue,
  brand,
  onBrand,
  onSaveDiscounts,
  onAddDiscount,
  onRemove,
  onEditDiscount,
  onIncentive,
  onScheme,
}: {
  catalogue: Catalogue
  brand: string
  onBrand: (code: string) => void
  onSaveDiscounts: (rows: { id: number; mode: string; value: number; applies_to: string; get_count: number }[]) => void
  onAddDiscount: (body: { brand_code: string; name: string; applies_to: string; amount: number; unit: string; mode: string; starts_on: string | null; ends_on: string | null }) => void
  onRemove: (id: number) => void
  onEditDiscount: (id: number, body: { amount?: number; mode?: string; applies_to?: string }) => void
  onIncentive: (id: number, body: { incentive?: number; incentive_on_bill?: boolean }) => void
  onScheme: (body: { brand_code: string; name: string; starts_on: string; ends_on: string; target_type: string; target: number; benefit: string; benefit_value: number; gift: string; last_year_achieved: number }) => void
}) {
  const chosen = catalogue.brands.find((item) => item.code === brand) ?? catalogue.brands[0]
  const code = chosen?.code ?? brand
  const general = catalogue.discounts.filter((row) => row.brand_code === code && row.kind !== "pd")
  const productDiscounts = catalogue.discounts.filter((row) => row.brand_code === code && row.kind === "pd")
  const schemes = catalogue.schemes.filter((row) => row.brand_code === code)
  const running = schemes.filter((row) => !row.closed)
  const closed = schemes.filter((row) => row.closed)
  const [editing, setEditing] = useState<"g" | "p" | null>(null)
  const [draft, setDraft] = useState<DiscountItem[]>([])
  const [showAdd, setShowAdd] = useState(false)
  const [showScheme, setShowScheme] = useState(false)
  const onBill = general.filter((row) => row.mode === "on" && row.kind !== "fg" && row.value).reduce((sum, row) => sum + row.value, 0)
  const afterBill = general.filter((row) => row.mode === "after" && row.value).reduce((sum, row) => sum + row.value, 0)
  const free = general.find((row) => row.kind === "fg")
  const quarter = running.find((row) => row.period_kind !== "year")
  const year = running.find((row) => row.period_kind === "year")

  function begin(which: "g" | "p") {
    setDraft(general.map((row) => ({ ...row })))
    setEditing(which)
  }

  return (
    <>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row">
          <b>Brand</b>
          <div className="chips">
            {catalogue.brands.map((item) => (
              <button key={item.code} type="button" className={item.code === code ? "chip on" : "chip"} onClick={() => { onBrand(item.code); setEditing(null); setShowAdd(false) }}>
                {item.name}
              </button>
            ))}
          </div>
        </div>
      </div>
      {catalogue.see_cost ? (
        <div className="kpis">
          <div className="kpi"><div className="lbl">On the bill</div><div className="v">{onBill.toFixed(2)}%</div><div className="s">general discounts{free && free.value && free.mode === "on" ? ` + buy ${free.value} get ${free.get_count}` : ""}</div></div>
          <div className="kpi"><div className="lbl">After the bill</div><div className="v">{afterBill.toFixed(2)}%</div><div className="s">credit notes from {chosen?.name}</div></div>
          <TargetKpi label="Quarterly target" scheme={quarter} />
          <TargetKpi label="Yearly target" scheme={year} />
        </div>
      ) : null}
      <div className="card">
        <h3>
          General discounts <small>apply to every {chosen?.name} tyre</small>
          <span className="sp" />
          {catalogue.can_change_prices && catalogue.see_cost ? (
            editing === "g" ? (
              <>
                <button type="button" className="btn ghost sm" onClick={() => setEditing(null)}>Cancel</button>
                <button type="button" className="btn pri sm" onClick={() => { onSaveDiscounts(draft.map((row) => ({ id: row.id, mode: row.mode, value: Number(row.value) || 0, applies_to: row.applies_to, get_count: row.get_count }))); setEditing(null) }}>Save</button>
              </>
            ) : <button type="button" className="btn sm" onClick={() => begin("g")}>Edit</button>
          ) : null}
        </h3>
        <DiscountTable rows={editing === "g" ? draft : general} editing={editing === "g"} onChange={setDraft} />
        <p className="note">On the bill lowers the invoice you pay. After the bill comes back as a credit note: it lowers the true landing cost but not the cash you pay today. Values start at zero until the shop enters the brand’s terms. Sample percentages from the reference file are not loaded.</p>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>
          Product discounts <small>for one product or a group of sizes</small>
          <span className="sp" />
          {catalogue.can_change_prices && catalogue.see_cost ? (
            editing === "p" ? (
              <button type="button" className="btn ghost sm" onClick={() => setEditing(null)}>Done</button>
            ) : <button type="button" className="btn sm" onClick={() => setEditing("p")}>Edit</button>
          ) : null}
          {catalogue.can_change_prices ? <button type="button" className="btn pri sm" onClick={() => setShowAdd((open) => !open)}>+ Add product discount</button> : null}
        </h3>
        {showAdd ? <ProductDiscountForm brand={code} products={catalogue.products.filter((row) => row.brand_code === code)} onSave={onAddDiscount} /> : null}
        <div className="tw">
          <table>
            <thead><tr><th>Discount</th><th>Product</th><th>Value</th><th>When</th><th>Valid</th>{catalogue.can_change_prices ? <th></th> : null}</tr></thead>
            <tbody>
              {catalogue.see_cost ? catalogue.products.filter((row) => row.brand_code === code && (row.incentive ?? 0) > 0).map((row) => (
                <tr key={`inc-${row.id}`}>
                  <td><b>SKU incentive</b></td>
                  <td>{row.size} · {row.pattern}</td>
                  <td>
                    {editing === "p" ? <input className="cell n" aria-label={`Incentive ${row.size}`} defaultValue={row.incentive} onBlur={(event) => onIncentive(row.id, { incentive: Number(event.target.value) || 0 })} /> : `${rupees(row.incentive ?? 0)} a tyre`}
                  </td>
                  <td>
                    {editing === "p" ? (
                      <select aria-label={`Incentive when ${row.size}`} defaultValue={row.incentive_on_bill ? "On bill" : "After bill"} onChange={(event) => onIncentive(row.id, { incentive_on_bill: event.target.value === "On bill" })}>
                        <option>On bill</option>
                        <option>After bill</option>
                      </select>
                    ) : row.incentive_on_bill ? "On the bill" : "After the bill"}
                  </td>
                  <td className="sub">Always</td>
                  {catalogue.can_change_prices ? <td></td> : null}
                </tr>
              )) : null}
              {productDiscounts.length === 0 ? <tr><td className="empty" colSpan={6}>No product discounts for {chosen?.name}. Use “+ Add product discount” for a focus size or a month-end push.</td></tr> : null}
              {productDiscounts.map((row) => (
                <tr key={row.id}>
                  <td><b>{row.name}</b></td>
                  <td>
                    {editing === "p" && catalogue.see_cost ? (
                      <select aria-label={`${row.name} product`} defaultValue={row.applies_to} onChange={(event) => onEditDiscount(row.id, { applies_to: event.target.value })}>
                        {SIZE_GROUPS.map((group) => <option key={group} value={group}>{group === "All SKUs" ? "All sizes" : group}</option>)}
                        {catalogue.products.filter((product) => product.brand_code === code).map((product) => <option key={product.id} value={`sku:${product.id}`}>{product.size} · {product.pattern}</option>)}
                      </select>
                    ) : appliesLabel(row.applies_to, catalogue.products)}
                  </td>
                  <td>
                    {editing === "p" && catalogue.see_cost ? (
                      <input className="cell n" aria-label={`${row.name} amount`} defaultValue={row.value} onBlur={(event) => onEditDiscount(row.id, { amount: Number(event.target.value) || 0 })} />
                    ) : catalogue.see_cost ? (row.unit === "%" ? `${row.value}%` : `${rupees(row.value)} a tyre`) : "—"}
                  </td>
                  <td>
                    {editing === "p" ? (
                      <select aria-label={`${row.name} when`} defaultValue={row.mode === "on" ? "On bill" : "After bill"} onChange={(event) => onEditDiscount(row.id, { mode: event.target.value })}>
                        <option>On bill</option>
                        <option>After bill</option>
                      </select>
                    ) : row.mode === "on" ? "On the bill" : "After the bill"}
                  </td>
                  <td className="sub">{row.starts_on || row.ends_on ? `${row.starts_on ?? "…"} – ${row.ends_on ?? "…"}` : "Always"}</td>
                  {catalogue.can_change_prices && editing === "p" ? <td><button type="button" className="btn ghost sm" onClick={() => onRemove(row.id)}>Remove</button></td> : catalogue.can_change_prices ? <td></td> : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <h2 className="sec">{chosen?.name} schemes <small>quarterly and yearly targets</small><span className="sp" /><button type="button" className="btn pri sm" disabled={!catalogue.can_change_prices} onClick={() => setShowScheme((open) => !open)}>+ Add scheme</button></h2>
      {showScheme && catalogue.can_change_prices ? <SchemeForm brand={code} brandName={chosen?.name ?? ""} onSave={onScheme} onCancel={() => setShowScheme(false)} /> : null}
      <div className="kpis">
        <div className="kpi"><div className="lbl">Targets completed</div><div className="v">{closed.filter((row) => row.hit).length} of {closed.length}</div><div className="s">{closed.length ? "ended targets that were hit" : "none ended yet"}</div></div>
        <div className="kpi"><div className="lbl">Earned</div><div className="v">{rupees(closed.reduce((sum, row) => sum + row.earned, 0))}</div><div className="s">from targets hit</div></div>
        <div className="kpi"><div className="lbl">Realised</div><div className="v">{rupees(schemes.reduce((sum, row) => sum + row.received, 0))}</div><div className="s">{schemes.reduce((sum, row) => sum + row.to_come, 0) > 0.5 ? `${rupees(schemes.reduce((sum, row) => sum + row.to_come, 0))} not yet received` : "all received"}</div></div>
      </div>
      <div className="lbl" style={{ margin: "4px 0 8px" }}>Running now</div>
      {closed.length > 0 ? (
        <div className="card" style={{ marginBottom: 14 }}>
          <h3>Completed <small>ended targets and their payout</small></h3>
          <div className="tw">
            <table>
              <thead><tr><th>Target</th><th>Period</th><th className="n">Achieved</th><th>Result</th><th className="n">Earned</th><th className="n">Received</th><th className="n">Still to come</th></tr></thead>
              <tbody>
                {closed.map((row) => (
                  <tr key={row.id}>
                    <td><b>{row.name}</b></td>
                    <td className="sub">{row.period}</td>
                    <td className="n">{row.target_type === "Tyres" ? `${row.achieved} of ${row.target} tyres` : `${rupees(row.achieved)} of ${rupees(row.target)}`}</td>
                    <td>{row.hit ? <span className="pill p-blue">Hit</span> : <span className="pill p-red">Missed</span>}</td>
                    <td className="n">{rupees(row.earned)}</td>
                    <td className="n">{rupees(row.received)}</td>
                    <td className="n">{row.to_come > 0 ? rupees(row.to_come) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
      {running.length === 0 ? <div className="card"><div className="empty">No scheme is running. Add one when the brand confirms a target. Progress counts posted inward purchases.</div></div> : (
        <div className="g2">
          {running.map((row) => (
            <div key={row.id} className="card">
              <div className="row">
                <div>
                  <div className="lbl">{row.period}</div>
                  <h3 style={{ margin: "4px 0 0" }}>{row.name}</h3>
                </div>
                <span className="sp" />
                <span className={`pill ${row.on_pace >= 1 ? "p-blue" : row.on_pace >= 0.85 ? "p-amber" : "p-red"}`}>{row.on_pace >= 1 ? "On pace" : row.on_pace >= 0.85 ? "Close" : "Behind"}</span>
              </div>
              <p><b>{percent(row.progress, 0)}</b> · {row.target_type === "Tyres" ? `${row.achieved} of ${row.target} tyres` : `${rupees(row.achieved)} of ${rupees(row.target)}`} · on pace for {percent(row.on_pace, 0)}</p>
              <p>Remaining <b>{row.hit ? "Done" : row.target_type === "Tyres" ? `${row.remaining} tyres` : rupees(row.remaining)}</b></p>
              <p className="note">{row.days_left} days left · achievement counts posted inward purchases of this brand.</p>
              <p className="note">Benefit {row.benefit_type === "%" ? `${row.benefit_value}% of value` : `₹${row.benefit_value} a tyre`} · Gift {row.gift || "—"}</p>
              <p className="note">If hit: {rupees(row.if_hit)} · Received {rupees(row.received)} · Still to come {row.to_come ? rupees(row.to_come) : "—"}</p>
              <p className="note">Last year {row.target_type === "Tyres" ? `${row.last_year_achieved} tyres` : rupees(row.last_year_achieved)}</p>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

function TargetKpi({ label, scheme }: { label: string; scheme: Catalogue["schemes"][number] | undefined }) {
  return (
    <div className="kpi">
      <div className="lbl">{label}</div>
      <div className="v">{scheme ? percent(scheme.progress, 0) : "—"}</div>
      <div className="s">{scheme ? `${scheme.days_left} days left` : "none running"}</div>
    </div>
  )
}

function discountValue(row: DiscountItem): string {
  if (row.kind === "fg") {
    return row.value ? `Buy ${row.value} get ${row.get_count}` : "—"
  }
  if (!row.value) {
    return "—"
  }
  return row.unit === "%" ? `${row.value}%` : `${row.value} ${row.unit}`
}

function DiscountTable({ rows, editing, onChange }: { rows: DiscountItem[]; editing: boolean; onChange: (rows: DiscountItem[]) => void }) {
  return (
    <div className="tw">
      <table>
        <thead><tr><th>Discount</th><th>Value</th><th>When</th><th>Applies to</th></tr></thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.id}>
              <td><b>{row.name}</b>{row.condition ? <div className="note">{row.condition}</div> : null}</td>
              <td>
                {editing ? (
                  row.kind === "fg" ? (
                    <span className="row">
                      Buy <input className="cell n" aria-label={`${row.name} buy`} value={row.value} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, value: Number(event.target.value) || 0 } : item))} />
                      get <input className="cell n" aria-label={`${row.name} get`} value={row.get_count} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, get_count: Math.max(1, Number(event.target.value) || 1) } : item))} />
                    </span>
                  ) : (
                    <span className="row"><input className="cell n" aria-label={row.name} value={row.value} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, value: Number(event.target.value) || 0 } : item))} /> <span className="note">{row.unit}</span></span>
                  )
                ) : (
                  discountValue(row)
                )}
              </td>
              <td>
                {editing ? (
                  <div className="seg">
                    <button type="button" className={row.mode === "on" ? "on" : undefined} onClick={() => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, mode: "on" } : item))}>On bill</button>
                    <button type="button" className={row.mode === "after" ? "on" : undefined} onClick={() => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, mode: "after" } : item))}>After bill</button>
                  </div>
                ) : row.mode === "on" ? "On the bill" : "After the bill"}
              </td>
              <td>
                {editing ? (
                  <select aria-label={`${row.name} applies`} value={SIZE_GROUPS.includes(row.applies_to) ? row.applies_to : "All SKUs"} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, applies_to: event.target.value } : item))}>
                    {SIZE_GROUPS.map((group) => <option key={group} value={group}>{group === "All SKUs" ? "All sizes" : group}</option>)}
                  </select>
                ) : <span className="sub">{row.applies_to === "All SKUs" ? "All sizes" : row.applies_to}</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ProductDiscountForm({
  brand,
  products,
  onSave,
}: {
  brand: string
  products: ProductItem[]
  onSave: (body: { brand_code: string; name: string; applies_to: string; amount: number; unit: string; mode: string; starts_on: string | null; ends_on: string | null }) => void
}) {
  const [name, setName] = useState("")
  const [applies, setApplies] = useState(SIZE_GROUPS[0])
  const [amount, setAmount] = useState("")
  const [unit, setUnit] = useState("₹/tyre")
  const [mode, setMode] = useState("After bill")
  const [from, setFrom] = useState("")
  const [to, setTo] = useState("")
  return (
    <div className="form" style={{ marginBottom: 12 }}>
      <Field label="Name"><input id="pd-name" value={name} placeholder="e.g. Month-end push" onChange={(event) => setName(event.target.value)} /></Field>
      <Field label="Product">
        <select id="pd-prod" value={applies} onChange={(event) => setApplies(event.target.value)}>
          {SIZE_GROUPS.map((group) => <option key={group} value={group}>{group === "All SKUs" ? "All sizes" : group}</option>)}
          {products.map((row) => <option key={row.id} value={`sku:${row.id}`}>{row.size} · {row.pattern}</option>)}
        </select>
      </Field>
      <Field label="Amount"><input id="pd-amt" inputMode="decimal" placeholder="150" value={amount} onChange={(event) => setAmount(event.target.value)} /></Field>
      <Field label="Unit"><select id="pd-unit" value={unit} onChange={(event) => setUnit(event.target.value)}><option>₹/tyre</option><option>%</option></select></Field>
      <Field label="When"><select id="pd-mode" value={mode} onChange={(event) => setMode(event.target.value)}><option>After bill</option><option>On bill</option></select></Field>
      <Field label="From (optional)"><input id="pd-from" type="date" value={from} onChange={(event) => setFrom(event.target.value)} /></Field>
      <Field label="To (optional)"><input id="pd-to" type="date" value={to} onChange={(event) => setTo(event.target.value)} /></Field>
      <div className="f"><label>&nbsp;</label><button type="button" className="btn pri" onClick={() => onSave({ brand_code: brand, name, applies_to: applies, amount: Number(amount) || 0, unit, mode, starts_on: from || null, ends_on: to || null })}>Save</button></div>
    </div>
  )
}

function SchemeForm({ brand, brandName, onSave, onCancel }: { brand: string; brandName: string; onSave: (body: { brand_code: string; name: string; starts_on: string; ends_on: string; target_type: string; target: number; benefit: string; benefit_value: number; gift: string; last_year_achieved: number }) => void; onCancel: () => void }) {
  const [name, setName] = useState("")
  const [from, setFrom] = useState("2026-11-01")
  const [to, setTo] = useState("2026-12-31")
  const [targetType, setTargetType] = useState("Tyres")
  const [target, setTarget] = useState("")
  const [benefit, setBenefit] = useState("₹ per tyre")
  const [benefitValue, setBenefitValue] = useState("")
  const [gift, setGift] = useState("")
  const [lastYear, setLastYear] = useState("")
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3>New scheme</h3>
      <div className="form">
        <Field label="Brand"><input id="s-brand" value={brandName} readOnly /></Field>
        <Field label="Scheme name"><input id="s-name" value={name} placeholder="e.g. Diwali volume push" onChange={(event) => setName(event.target.value)} /></Field>
        <Field label="From"><input id="s-from" type="date" value={from} onChange={(event) => setFrom(event.target.value)} /></Field>
        <Field label="To"><input id="s-to" type="date" value={to} onChange={(event) => setTo(event.target.value)} /></Field>
        <Field label="Target type"><select id="s-tt" value={targetType} onChange={(event) => setTargetType(event.target.value)}><option>Tyres</option><option>Value (₹)</option></select></Field>
        <Field label="Target"><input id="s-target" inputMode="numeric" placeholder="e.g. 300" value={target} onChange={(event) => setTarget(event.target.value)} /></Field>
        <Field label="Benefit"><select id="s-bt" value={benefit} onChange={(event) => setBenefit(event.target.value)}><option>₹ per tyre</option><option>% of value</option><option>Gift only</option></select></Field>
        <Field label="Benefit value"><input id="s-bv" inputMode="decimal" placeholder="e.g. 120" value={benefitValue} onChange={(event) => setBenefitValue(event.target.value)} /></Field>
        <Field label="Gift (optional)"><input id="s-gift" value={gift} placeholder="e.g. Gold coin 5 g" onChange={(event) => setGift(event.target.value)} /></Field>
        <Field label="Last year achieved"><input id="s-ly" inputMode="numeric" placeholder="optional" value={lastYear} onChange={(event) => setLastYear(event.target.value)} /></Field>
      </div>
      <div className="row" style={{ marginTop: 12 }}>
        <button type="button" className="btn pri" onClick={() => onSave({ brand_code: brand, name, starts_on: from, ends_on: to, target_type: targetType, target: Number(target), benefit, benefit_value: Number(benefitValue) || 0, gift, last_year_achieved: Number(lastYear) || 0 })}>Save scheme</button>
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  )
}

function appliesLabel(value: string, products: ProductItem[]): string {
  if (value.startsWith("sku:")) {
    const match = products.find((row) => String(row.id) === value.slice(4))
    return match ? `${match.size} · ${match.pattern}` : value
  }
  return value === "All SKUs" ? "All sizes" : value
}

function Products({ catalogue, onCreate, onImported }: { catalogue: Catalogue; onCreate: (body: { brand_code: string; size: string; pattern: string; load_index: number; speed_rating: string; gst_code: string; sku?: string; extra_load?: boolean; basic_dealer_price?: number | null; invoice?: number | null; rsp?: number | null; mrp?: number | null; selling?: number | null }) => void; onImported: (catalogue: Catalogue) => void }) {
  const [brand, setBrand] = useState("All brands")
  const [size, setSize] = useState("All sizes")
  const [query, setQuery] = useState("")
  const [adding, setAdding] = useState(false)
  const [open, setOpen] = useState<ProductItem | null>(null)
  const [pattern, setPattern] = useState("")
  const [load, setLoad] = useState("")
  const [speed, setSpeed] = useState("H")
  const [gst, setGst] = useState("car")
  const [sku, setSku] = useState("")
  const [extraLoad, setExtraLoad] = useState(false)
  const [basic, setBasic] = useState("")
  const [invoice, setInvoice] = useState("")
  const [rsp, setRsp] = useState("")
  const [mrp, setMrp] = useState("")
  const [selling, setSelling] = useState("")
  const optionalPrice = (value: string) => (value.trim() ? Number(value) : null)
  const [newBrand, setNewBrand] = useState(catalogue.brands[0]?.code ?? "MRF")
  const [newSize, setNewSize] = useState(catalogue.sizes[0]?.label ?? "")
  const needle = query.trim().toLowerCase()
  const visible = catalogue.products.filter((row) => (brand === "All brands" || row.brand_name === brand) && (size === "All sizes" || row.size === size) && (!needle || `${row.brand_name} ${row.pattern} ${row.size}`.toLowerCase().includes(needle)))
  const below = catalogue.products.filter((row) => row.below).length
  const tyreGst = catalogue.gst.filter((row) => !row.is_service)
  return (
    <>
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="row">
          <div>
            <h3 style={{ margin: 0 }}>Product catalogue <small>{catalogue.products.length} products · {catalogue.brands.length} brands · {catalogue.sizes.length} sizes</small></h3>
            <div className="note">Details come from each tyre company’s catalogue and are kept up to date centrally. A product missing from the catalogue can be added by the shop; it is marked “Added by shop”.</div>
          </div>
          <span className="sp" />
          {catalogue.can_change_prices ? <button type="button" className="btn pri sm" onClick={() => setAdding((openForm) => !openForm)}>+ Add product</button> : null}
        </div>
        {catalogue.can_change_prices ? <ProductImport onImported={onImported} /> : null}
        {adding ? (
          <>
            <div className="form" style={{ marginTop: 12 }}>
              <Field label="Brand"><select id="ap-brand" value={newBrand} onChange={(event) => setNewBrand(event.target.value)}>{catalogue.brands.map((row) => <option key={row.code} value={row.code}>{row.name}</option>)}</select></Field>
              <Field label="Size"><input id="ap-size" list="known-sizes" value={newSize} placeholder="185/65 R15" onChange={(event) => setNewSize(event.target.value)} /><datalist id="known-sizes">{catalogue.sizes.map((row) => <option key={row.label} value={row.label} />)}</datalist></Field>
              <Field label="Pattern"><input id="ap-pat" placeholder="e.g. ZLX" value={pattern} onChange={(event) => setPattern(event.target.value)} /></Field>
              <Field label="Load index"><input id="ap-li" inputMode="numeric" placeholder="88" value={load} onChange={(event) => setLoad(event.target.value)} /></Field>
              <Field label="Speed rating"><select id="ap-sr" value={speed} onChange={(event) => setSpeed(event.target.value)}>{SPEED_RATINGS.map((rating) => <option key={rating}>{rating}</option>)}</select></Field>
              <Field label="GST category"><select id="ap-cat" value={gst} onChange={(event) => setGst(event.target.value)}>{tyreGst.map((row) => <option key={row.code} value={row.code}>{row.name} · {row.rate}%</option>)}</select></Field>
              <Field label="Source SKU"><input id="ap-sku" value={sku} onChange={(event) => setSku(event.target.value)} /></Field>
              <Field label="Extra load (XL)"><label><input id="ap-xl" type="checkbox" checked={extraLoad} onChange={(event) => setExtraLoad(event.target.checked)} /> XL</label></Field>
              <Field label="Basic / dealer price (₹)"><input id="ap-basic" inputMode="numeric" value={basic} onChange={(event) => setBasic(event.target.value)} /></Field>
              <Field label="Invoice price (₹, ex-GST)"><input id="ap-inv" inputMode="numeric" value={invoice} onChange={(event) => setInvoice(event.target.value)} /></Field>
              <Field label="RSP (₹, ex-GST)"><input id="ap-rsp" inputMode="numeric" value={rsp} onChange={(event) => setRsp(event.target.value)} /></Field>
              <Field label="MRP (₹)"><input id="ap-mrp" inputMode="numeric" value={mrp} onChange={(event) => setMrp(event.target.value)} /></Field>
              <Field label="Selling price (₹, ex-GST)"><input id="ap-mop" inputMode="numeric" value={selling} onChange={(event) => setSelling(event.target.value)} /></Field>
              <div className="f"><label>&nbsp;</label><button type="button" className="btn pri" onClick={() => onCreate({ brand_code: newBrand, size: newSize, pattern, load_index: Number(load) || 0, speed_rating: speed, gst_code: gst, sku: sku.trim() || undefined, extra_load: extraLoad, basic_dealer_price: optionalPrice(basic), invoice: optionalPrice(invoice), rsp: optionalPrice(rsp), mrp: optionalPrice(mrp), selling: optionalPrice(selling) })}>Save product</button></div>
            </div>
            <p className="note">Tread, warranty and claimed life come from the brand’s details. Type a size if it is not in the list yet. Stock comes in through Inward; discounts from Schemes apply automatically.</p>
          </>
        ) : null}
      </div>
      <div className="form">
        <Field label="Search"><input id="pr-search" aria-label="Search" value={query} placeholder="Brand, pattern or size" onChange={(event) => setQuery(event.target.value)} /></Field>
        <Field label="Brand"><select id="pr-brand" value={brand} onChange={(event) => setBrand(event.target.value)}><option>All brands</option>{catalogue.brands.map((row) => <option key={row.code}>{row.name}</option>)}</select></Field>
        <Field label="Size"><select id="pr-size" value={size} onChange={(event) => setSize(event.target.value)}><option>All sizes</option>{catalogue.sizes.map((row) => <option key={row.label}>{row.label}</option>)}</select></Field>
        <Field label="Fits car"><select id="pr-model" defaultValue="Any car"><option>Any car</option></select></Field>
      </div>
      <div className="card">
        <div className="tw">
          <table>
            <thead><tr><th>Product</th><th>Fits</th><th>Load · speed</th><th>Tread</th><th className="n">Warranty</th><th className="n">Claimed life</th><th className="n">MRP</th></tr></thead>
            <tbody>
              {visible.map((row) => {
                const claims = catalogue.brands.find((item) => item.code === row.brand_code)
                return (
                  <tr key={row.id} className="click" onClick={() => setOpen(row)}>
                    <td>
                      <span className="dotb" style={{ background: row.color }} /><b>{row.brand_name} {row.pattern}</b>
                      {row.added_by_shop ? <span className="pill p-amber"> Added by shop</span> : null}
                      <div className="note">{row.size} · Radial · Tubeless{row.sku ? ` · ${row.sku}` : ""}{row.extra_load ? " · XL" : ""}</div>
                    </td>
                    <td className="note">—</td>
                    <td>{row.load_index} {row.speed_rating}{row.below ? <span className="pill p-red"> Below {row.required_load} {row.required_speed}</span> : null}</td>
                    <td>{claims?.tread || "—"}</td>
                    <td className="n">{claims?.warranty_years ? `${claims.warranty_years} yrs` : "—"}</td>
                    <td className="n">{claims?.claimed_km ? `${claims.claimed_km / 1000}k km` : "—"}</td>
                    <td className="n">{row.mrp == null ? "Not available" : rupees(row.mrp)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        {visible.length === 0 ? <div className="note" style={{ padding: 12 }}>No product matches these filters.</div> : null}
        <div className="note" style={{ marginTop: 12 }}>
          <p>Which tyres fit a given car? No cars are on file yet, so the car filter stays on Any car.</p>
          <p>Which products are rated below what the size needs? {below} of {catalogue.products.length} have a lower load or speed rating than the size calls for; the bill warns before selling them.</p>
          <p>Which brand claims the longest life? No brand life claim is on file. Claims stay empty until the tyre company catalogue is loaded. Sample claims are not copied in.</p>
        </div>
      </div>
      {open ? <ProductDialog product={open} catalogue={catalogue} onClose={() => setOpen(null)} /> : null}
    </>
  )
}

function ProductDialog({ product, catalogue, onClose }: { product: ProductItem; catalogue: Catalogue; onClose: () => void }) {
  const brand = catalogue.brands.find((row) => row.code === product.brand_code)
  const version = catalogue.versions.find((row) => row.brand_code === product.brand_code && row.current)
  const width = product.size.match(/(\d+)\/(\d+) R(\d+)/)
  return (
    <div className="modal" onClick={onClose}>
      <div className="box" role="dialog" aria-label={product.pattern} onClick={(event) => event.stopPropagation()}>
        <div className="row">
          <div>
            <div className="lbl">{product.brand_name} catalogue · read only</div>
            <h2 style={{ margin: "2px 0 0" }}>{product.brand_name} {product.pattern} {product.size}</h2>
            <div className="note">{brand?.line_name || "Shop-added product"}</div>
          </div>
          <span className="sp" />
          <button type="button" className="btn" onClick={onClose}>Close</button>
        </div>
        <div className="g2" style={{ marginTop: 14 }}>
          <div>
            <div className="lbl">Size and build</div>
            <p>Size {product.size}</p>
            <p>Width · profile · rim {width ? `${width[1]} mm · ${width[2]}% · ${width[3]} in` : "—"}</p>
            <p>Load index · speed {product.load_index} · {product.speed_rating}{product.below ? ` · size needs ${product.required_load} ${product.required_speed}` : ""}</p>
            <p>Construction Radial · Tubeless</p>
            <p>Tread pattern {brand?.tread || "—"}</p>
            <p>Fits —</p>
            <p>Warranty {brand?.warranty_years ? `${brand.warranty_years} years` : "—"}</p>
            <p>Claimed life {brand?.claimed_km ? `${brand.claimed_km.toLocaleString("en-IN")} km` : "—"}</p>
          </div>
          <div>
            <div className="lbl">Tax and price</div>
            <p>GST category {product.gst_name}</p>
            <p>HSN · GST {product.hsn} · {product.gst_rate}%</p>
            <p>MRP {product.mrp == null ? "Not available" : rupees(product.mrp)}</p>
            {product.rsp_incl != null ? <p>RSP incl. GST {rupees(product.rsp_incl)}</p> : null}
            <p>Our selling price {product.selling_incl == null ? "Not set in Price lists" : rupees(product.selling_incl)}</p>
            {product.sku ? <p>Source SKU {product.sku}</p> : null}
            {product.extra_load ? <p>Extra load XL</p> : null}
            <p>Price list {version ? `v${version.version} from ${version.effective_on}` : "—"}</p>
            <p>Name in Tally {product.brand_name} {product.pattern} {product.size}</p>
          </div>
        </div>
        <p className="note">Changes to these details come from {product.brand_name}. If something is wrong, report it to the brand rep or Black’N’Round support. Brand claims and the car list are not on file.</p>
      </div>
    </div>
  )
}

function GstRates({ catalogue, onSave }: { catalogue: Catalogue; onSave: (code: string, body: { rate: number; hsn: string; effective_from: string }) => void }) {
  const [editing, setEditing] = useState<string | null>(null)
  const [rate, setRate] = useState("")
  const [hsn, setHsn] = useState("")
  const [effective, setEffective] = useState("")
  return (
    <>
      <div className="card">
        <h3>GST rates <small>one rate per category · every bill, purchase and Tally entry reads from here</small></h3>
        <div className="tw">
          <table>
            <thead><tr><th>Category</th><th>HSN / SAC</th><th className="n">GST</th><th>On a bill</th><th>Effective from</th><th className="n">Products</th>{catalogue.can_edit_gst ? <th></th> : null}</tr></thead>
            <tbody>
              {catalogue.gst.map((row) => {
                const split = `CGST ${row.rate / 2}% + SGST ${row.rate / 2}% · other state: IGST ${row.rate}%`
                if (editing === row.code) {
                  return (
                    <tr key={row.code}>
                      <td><b>{row.name}</b></td>
                      <td><input id="gs-h" className="cell" style={{ width: 110, textAlign: "left" }} value={hsn} onChange={(event) => setHsn(event.target.value)} /></td>
                      <td className="n"><input id="gs-g" className="cell n" value={rate} onChange={(event) => setRate(event.target.value)} /></td>
                      <td className="sub">{split}</td>
                      <td><input id="gs-e" className="cell" style={{ width: 150, textAlign: "left" }} value={effective} onChange={(event) => setEffective(event.target.value)} /></td>
                      <td className="n">{row.is_service ? "—" : row.product_count}</td>
                      <td>
                        <button type="button" className="btn ghost sm" onClick={() => setEditing(null)}>Cancel</button>{" "}
                        <button type="button" className="btn pri sm" onClick={() => { onSave(row.code, { rate: Number(rate), hsn, effective_from: effective }); setEditing(null) }}>Save</button>
                      </td>
                    </tr>
                  )
                }
                return (
                  <tr key={row.code}>
                    <td><b>{row.name}</b></td>
                    <td>{row.hsn}</td>
                    <td className="n"><b>{row.rate}%</b></td>
                    <td className="sub">{split}</td>
                    <td>{row.effective_from}</td>
                    <td className="n">{row.is_service ? "—" : row.product_count}</td>
                    {catalogue.can_edit_gst ? <td><button type="button" className="btn ghost sm" onClick={() => { setEditing(row.code); setRate(String(row.rate)); setHsn(row.hsn); setEffective(row.effective_from) }}>Change</button></td> : null}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="note">Rates as revised by the GST Council from 22 Sep 2025. Change a rate only on the CA’s advice; bills already made keep the rate they were billed at. Services are always billed on their own lines with their SAC code.</p>
      </div>
      {catalogue.gst_history.length > 0 ? (
        <div className="card">
          <h3>Earlier rates <small>kept for returns and audit</small></h3>
          <div className="tw">
            <table>
              <thead><tr><th>Category</th><th>HSN / SAC</th><th className="n">GST</th><th>Effective from</th><th>Replaced on</th></tr></thead>
              <tbody>
                {catalogue.gst_history.map((row) => (
                  <tr key={`${row.name}-${row.replaced_on}-${row.rate}`}>
                    <td>{row.name}</td><td>{row.hsn}</td><td className="n">{row.rate}%</td><td>{row.effective_from}</td><td>{row.replaced_on}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </>
  )
}

function ProductImport({ onImported }: { onImported: (catalogue: Catalogue) => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<{ ready: { line: number; brand_code: string; size: string; pattern: string }[]; updates?: { line: number }[]; duplicates: { line: number; error: string }[]; errors: { line: number; error: string }[] } | null>(null)
  const [problem, setProblem] = useState("")
  return (
    <div style={{ marginTop: 12 }}>
      <label className="btn sm">
        Choose product CSV
        <input
          type="file"
          accept=".csv,text/csv"
          hidden
          onChange={(event) => {
            const next = event.target.files?.[0] ?? null
            setFile(next)
            setPreview(null)
            setProblem("")
            if (!next) return
            void previewProductImport(next)
              .then(setPreview)
              .catch((error: unknown) => setProblem(errorMessage(error, "The product file could not be read.")))
          }}
        />
      </label>
      {problem ? <p className="note">{problem}</p> : null}
      {preview ? (
        <div className="note" style={{ marginTop: 8 }}>
          {preview.ready.length} ready · {preview.updates?.length ?? 0} updates · {preview.duplicates.length} existing · {preview.errors.length} errors
          {preview.errors.concat(preview.duplicates).slice(0, 6).map((row) => (
            <div key={`${row.line}-${row.error}`}>Line {row.line}: {row.error}</div>
          ))}
          <button
            className="btn pri sm"
            type="button"
            disabled={!file || (preview.ready.length === 0 && (preview.updates?.length ?? 0) === 0) || preview.errors.length > 0}
            onClick={() => {
              if (!file) return
              void confirmProductImport(file)
                .then(onImported)
                .catch((error: unknown) => setProblem(errorMessage(error, "The products were not imported.")))
            }}
          >
            Import {preview.ready.length + (preview.updates?.length ?? 0)} products
          </button>
        </div>
      ) : null}
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  const first = Children.toArray(children)[0]
  const id =
    isValidElement<{ id?: unknown }>(first) && typeof first.props.id === "string" ? first.props.id : undefined
  return (
    <div className="f">
      <label htmlFor={id}>{label}</label>
      {children}
    </div>
  )
}
