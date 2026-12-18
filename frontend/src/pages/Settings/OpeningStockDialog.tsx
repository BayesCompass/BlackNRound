import { useEffect, useMemo, useState } from "react"
import { fetchOpeningStock, saveOpeningStock, type OpeningProduct, type OpeningSheet } from "../../services/orders"
import type { WorkshopLocation } from "../../types/settings"
import { errorMessage } from "../../utils/errors"

function openingStore(locationId: number): string {
  return `opening-stock-${locationId}`
}

function draftStore(locationId: number): string {
  return `opening-stock-draft-${locationId}`
}

function openingKey(locationId: number): string {
  const stored = sessionStorage.getItem(openingStore(locationId))
  if (stored) return stored
  const next = `${locationId}-${Date.now()}`
  sessionStorage.setItem(openingStore(locationId), next)
  return next
}

type Draft = {
  quantity: string
  cost: string
  dot: string
}

type DraftMap = Record<string, Draft>

const WHOLE = /^\d+$/
const COST = /^\d+(\.\d{1,2})?$/
const DOT = /^(\d{1,2})\/?(\d{2})$/

function readDrafts(locationId: number): DraftMap {
  try {
    const raw = sessionStorage.getItem(draftStore(locationId))
    if (!raw) return {}
    const parsed = JSON.parse(raw) as DraftMap
    return parsed && typeof parsed === "object" ? parsed : {}
  } catch {
    return {}
  }
}

function writeDrafts(locationId: number, drafts: DraftMap) {
  sessionStorage.setItem(draftStore(locationId), JSON.stringify(drafts))
}

function suggestedCost(product: OpeningProduct): string {
  return product.suggested_cost == null ? "" : String(Math.round(product.suggested_cost))
}

function draftsFromSheet(locationId: number, products: OpeningProduct[]): DraftMap {
  const saved = readDrafts(locationId)
  const next: DraftMap = {}
  for (const product of products) {
    const kept = saved[String(product.product_id)]
    next[String(product.product_id)] = {
      quantity: kept?.quantity ?? "",
      cost: kept?.cost ?? suggestedCost(product),
      dot: kept?.dot ?? "",
    }
  }
  return next
}

function enteredQuantity(value: string): number {
  const text = value.trim()
  if (!text) return 0
  if (!WHOLE.test(text)) return Number.NaN
  return Number(text)
}

function dotProblem(value: string): boolean {
  const text = value.trim().replace(/\s/g, "")
  if (!text) return false
  const match = DOT.exec(text)
  if (!match) return true
  const week = Number(match[1])
  return week < 1 || week > 53
}

export function OpeningStockDialog({
  location,
  onClose,
  onSaved,
}: {
  location: WorkshopLocation
  onClose: () => void
  onSaved: (message: string) => void
}) {
  const [sheet, setSheet] = useState<OpeningSheet | null>(null)
  const [drafts, setDrafts] = useState<DraftMap>({})
  const [brand, setBrand] = useState("")
  const [problem, setProblem] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [submissionKey] = useState(() => openingKey(location.id))

  useEffect(() => {
    let cancelled = false
    fetchOpeningStock(location.id)
      .then((next) => {
        if (cancelled) return
        setSheet(next)
        setDrafts(draftsFromSheet(location.id, next.products))
        setBrand(next.brands[0]?.code ?? "")
      })
      .catch((error: unknown) => {
        if (!cancelled) setProblem(errorMessage(error, "Opening stock could not be loaded."))
      })
    return () => {
      cancelled = true
    }
  }, [location.id])

  const brands = sheet?.brands ?? []
  const products = useMemo(
    () => (sheet?.products ?? []).filter((product) => product.brand_code === brand),
    [sheet, brand],
  )

  const ready = useMemo(() => {
    let sizes = 0
    let tyres = 0
    for (const product of sheet?.products ?? []) {
      const quantity = enteredQuantity(drafts[String(product.product_id)]?.quantity ?? "")
      if (quantity > 0) {
        sizes += 1
        tyres += quantity
      }
    }
    return { sizes, tyres }
  }, [sheet, drafts])

  const enteredByBrand = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const product of sheet?.products ?? []) {
      const quantity = enteredQuantity(drafts[String(product.product_id)]?.quantity ?? "")
      if (quantity > 0) counts[product.brand_code] = (counts[product.brand_code] ?? 0) + 1
    }
    return counts
  }, [sheet, drafts])

  function update(productId: number, patch: Partial<Draft>) {
    setDrafts((current) => {
      const key = String(productId)
      const previous = current[key] ?? { quantity: "", cost: "", dot: "" }
      const next = {
        ...current,
        [key]: { ...previous, ...patch },
      }
      writeDrafts(location.id, next)
      return next
    })
  }

  async function save() {
    if (saving || !sheet) return
    const lines: { product_id: number; quantity: number; unit_cost: number; dot: string }[] = []
    for (const product of sheet.products) {
      const draft = drafts[String(product.product_id)] ?? { quantity: "", cost: suggestedCost(product), dot: "" }
      const rawQty = draft.quantity.trim()
      if (rawQty && !WHOLE.test(rawQty)) {
        setProblem(`Add qty must be a whole number, zero or more: check ${product.size}.`)
        return
      }
      const quantity = enteredQuantity(draft.quantity)
      if (quantity === 0) continue
      const costText = draft.cost.trim()
      if (!COST.test(costText)) {
        setProblem(`Enter a cost of zero or more for ${product.size}.`)
        return
      }
      if (dotProblem(draft.dot)) {
        setProblem(`DOT should be week/year, e.g. 38/26: check ${product.size}.`)
        return
      }
      lines.push({
        product_id: product.product_id,
        quantity,
        unit_cost: Number(costText),
        dot: draft.dot.trim(),
      })
    }
    if (!lines.length) {
      setProblem("Type a quantity against at least one size.")
      return
    }
    setSaving(true)
    setProblem(null)
    try {
      const saved = await saveOpeningStock(location.id, {
        idempotency_key: submissionKey,
        lines,
      })
      sessionStorage.removeItem(openingStore(location.id))
      sessionStorage.removeItem(draftStore(location.id))
      onSaved(saved.message ?? "Opening stock saved.")
      onClose()
    } catch (error: unknown) {
      setProblem(errorMessage(error, "Opening stock could not be saved."))
      setSaving(false)
    }
  }

  return (
    <div className="modal">
      <div className="box wide opening-stock" role="dialog" aria-labelledby="open-title">
        <div className="row" style={{ marginBottom: 10 }}>
          <div>
            <div className="lbl">Opening stock</div>
            <h2 id="open-title" style={{ margin: "2px 0 0", fontFamily: "var(--font-display)" }}>{location.name}</h2>
            <div className="note">Type the number of tyres against each size. Cost is the landing cost from the price list; change it if yours differs. DOT (week/year, e.g. 38/26) is optional.</div>
          </div>
          <span className="sp" />
          <button className="btn" type="button" onClick={onClose}>Close</button>
        </div>
        {problem ? <p className="note">{problem}</p> : null}
        {!sheet && !problem ? <p>Loading products…</p> : null}
        {sheet ? (
          <>
            <div className="row" style={{ gap: 10, marginBottom: 10 }}>
              <div className="f">
                <label htmlFor="opening-brand">Brand</label>
                <select id="opening-brand" aria-label="Brand" value={brand} onChange={(event) => setBrand(event.target.value)}>
                  {brands.map((item) => {
                    const count = enteredByBrand[item.code] ?? 0
                    return (
                      <option key={item.code} value={item.code}>
                        {item.name}{count ? ` (${count} sizes entered)` : ""}
                      </option>
                    )
                  })}
                </select>
              </div>
              <span className="sp" />
              <span className="note">
                {ready.sizes ? `${ready.sizes} sizes · ${ready.tyres} tyres ready to save` : "Nothing entered yet"}
              </span>
            </div>
            <div className="tw opening-stock-table">
              <table>
                <thead>
                  <tr>
                    <th>Size</th>
                    <th>Pattern</th>
                    <th className="n">Here now</th>
                    <th className="n">Add qty</th>
                    <th className="n">Cost per tyre (ex-GST)</th>
                    <th>DOT</th>
                  </tr>
                </thead>
                <tbody>
                  {products.length === 0 ? (
                    <tr><td colSpan={6} className="empty">{brands.length ? "No products for this brand." : "No catalogue products yet."}</td></tr>
                  ) : products.map((product) => {
                    const draft = drafts[String(product.product_id)] ?? { quantity: "", cost: suggestedCost(product), dot: "" }
                    return (
                      <tr key={product.product_id}>
                        <td><b>{product.size}</b></td>
                        <td>{product.pattern}</td>
                        <td className="n">{product.here_now || "·"}</td>
                        <td className="n">
                          <input
                            className="cell n"
                            style={{ width: 70 }}
                            inputMode="numeric"
                            aria-label={`Add qty ${product.size} ${product.pattern}`}
                            value={draft.quantity}
                            placeholder="0"
                            onChange={(event) => update(product.product_id, { quantity: event.target.value })}
                          />
                        </td>
                        <td className="n">
                          <input
                            className="cell n"
                            style={{ width: 90 }}
                            inputMode="decimal"
                            aria-label={`Cost per tyre ${product.size} ${product.pattern}`}
                            value={draft.cost}
                            onChange={(event) => update(product.product_id, { cost: event.target.value })}
                          />
                        </td>
                        <td>
                          <input
                            className="cell"
                            style={{ width: 70 }}
                            aria-label={`DOT ${product.size} ${product.pattern}`}
                            value={draft.dot}
                            placeholder="38/26"
                            onChange={(event) => update(product.product_id, { dot: event.target.value })}
                          />
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <div className="row opening-stock-foot" style={{ marginTop: 14 }}>
              <span className="note">Switch brand to enter more; what you typed is kept.</span>
              <span className="sp" />
              <button className="btn pri" type="button" disabled={saving} onClick={() => void save()}>
                Save to {location.name}
              </button>
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}
