import type { CustomerIntelligence, IntelligenceEvidence, PurchaseHistory } from "../../types/billing"
import { rupees, shortDate } from "./billingMath"

function evidenceText(evidence: IntelligenceEvidence[] | undefined): string {
  if (!evidence?.length) return ""
  return evidence.map((item) => `${item.invoice_number} · ${shortDate(item.bill_date)}`).join("; ")
}

function basisLabel(basis: string | undefined): string {
  if (basis === "catalogue_match") return "Catalogue matching"
  if (basis === "previous_product" || basis === "previous_brand_or_pattern") return "Purchase history"
  return basis || "Match basis not recorded"
}

function chargeLabel(charge: string, category: string | undefined): string {
  if (charge === "conditional") return "Conditional"
  if (charge === "recorded" || category === "historical") return "Recorded history"
  return charge || "Charge not recorded"
}

function priceLabel(selling: number | null | undefined): string {
  return selling == null ? "Price not recorded" : rupees(selling)
}

function stockLabel(stock: number | null | undefined): string {
  return stock == null ? "Stock not recorded" : `${stock} visible`
}

export function RecommendationsPanel({
  history,
  status,
  intelligence,
  intelligenceStatus,
  intelligenceError,
  onRetryIntelligence,
}: {
  history: PurchaseHistory | null
  status: "idle" | "loading" | "ready" | "error"
  intelligence: CustomerIntelligence | null
  intelligenceStatus: "idle" | "loading" | "ready" | "error"
  intelligenceError: string | null
  onRetryIntelligence?: () => void
}) {
  const tyres = history?.bills.flatMap((bill) =>
    bill.lines.map((line) => ({
      key: `${bill.id}-${line.id}`,
      invoice: bill.number,
      date: bill.date,
      label: `${line.brand_name} ${line.pattern} ${line.size}`,
      quantity: line.quantity,
    })),
  ) ?? []
  const services = history?.bills.flatMap((bill) =>
    bill.services.map((service) => ({
      key: `${bill.id}-${service.name}`,
      invoice: bill.number,
      date: bill.date,
      label: service.name,
      free: service.free,
    })),
  ) ?? []

  return (
    <section className="card bill-reco">
      <h3>
        Recommendations <small>history first</small>
      </h3>
      <p className="note">
        The items below are previous purchases from this customer&apos;s invoices. They are historical records, not AI recommendations.
      </p>
      {status === "idle" ? <p className="note">Select a customer to see what they bought before.</p> : null}
      {status === "loading" ? <p className="note">Loading purchase history…</p> : null}
      {status === "error" ? <p className="note">Purchase history could not be loaded, so no historical purchases are shown.</p> : null}
      {status === "ready" && tyres.length === 0 && services.length === 0 ? (
        <p className="note">No previous tyre or service purchases to show.</p>
      ) : null}
      {status === "ready" && tyres.length > 0 ? (
        <div className="brec">
          <div className="lbl">Previous tyre purchases</div>
          {tyres.slice(0, 6).map((item, index) => (
            <div key={item.key} className="brc">
              <div className="brk">{index + 1}</div>
              <div>
                <div className="t">{item.label}</div>
                <div className="note">
                  {item.quantity} bought on {item.invoice} · {shortDate(item.date)}
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : null}
      {status === "ready" && services.length > 0 ? (
        <div style={{ marginTop: 12 }}>
          <div className="lbl">Previous services</div>
          <ul>
            {services.slice(0, 6).map((item) => (
              <li key={item.key}>
                {item.label}
                {item.free ? " · free" : ""} · {item.invoice} · {shortDate(item.date)}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="bill-ai">
        <div className="lbl">Customer intelligence</div>
        <p className="note">Recorded purchase facts and catalogue matches. Final service charges are determined during billing.</p>
        {intelligenceStatus === "idle" ? <p className="note">Select a customer to load purchase insights.</p> : null}
        {intelligenceStatus === "loading" ? <p className="note">Loading customer intelligence…</p> : null}
        {intelligenceStatus === "error" ? (
          <div>
            <p className="note">{intelligenceError || "Customer intelligence could not be loaded."} Billing can still continue.</p>
            {onRetryIntelligence ? (
              <button type="button" className="btn ghost" onClick={onRetryIntelligence}>
                Retry intelligence
              </button>
            ) : null}
          </div>
        ) : null}
        {intelligenceStatus === "ready" && intelligence ? <IntelligenceSections intelligence={intelligence} /> : null}
      </div>
    </section>
  )
}

function IntelligenceSections({ intelligence }: { intelligence: CustomerIntelligence }) {
  const summary = intelligence.purchase_summary
  const frequency = intelligence.purchase_frequency
  const missingSize = !intelligence.size_choice?.size

  return (
    <>
      <div className="brec">
        <div className="lbl">Customer insights</div>
        <p className="note">
          {summary?.bill_count ?? 0} bills · {summary?.tyre_quantity ?? 0} tyres
          {summary?.latest_bill_date ? ` · latest ${shortDate(summary.latest_bill_date)}` : ""}
          {frequency ? ` · ${frequency.span_days} day span` : ""}
        </p>
        {intelligence.size_choice?.reason ? <p className="note">{intelligence.size_choice.reason}</p> : null}
        {missingSize ? <p className="note">No product recommendations are shown until a vehicle or size is selected.</p> : null}
        <HistoryList
          label="Recorded brands"
          rows={(intelligence.brand_preferences ?? []).map((row) => `${row.brand_name || "No brand"} · ${row.quantity} tyres · ${row.bill_count} bills`)}
        />
        <HistoryList
          label="Recorded sizes"
          rows={(intelligence.tyre_sizes ?? []).map((row) => `${row.size || "No size"} · ${row.quantity} tyres`)}
        />
        <HistoryList
          label="Recorded patterns"
          rows={(intelligence.patterns ?? []).map((row) => `${row.pattern || "No pattern"} · ${row.quantity} tyres`)}
        />
        <HistoryList
          label="Repeat purchases"
          rows={(intelligence.repeat_purchases ?? []).map(
            (row) => `${row.brand_name || "No brand"} ${row.pattern || "No pattern"} ${row.size || "No size"} · ${row.bill_count} bills`,
          )}
        />
        {(intelligence.insights ?? []).length ? (
          <div>
            <div className="lbl">Insights</div>
            <ul>
              {intelligence.insights.map((insight) => (
                <li key={insight.id}>
                  {insight.text}
                  {evidenceText(insight.evidence) ? <div className="note">{evidenceText(insight.evidence)}</div> : null}
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="note">No recorded insights for this customer.</p>
        )}
        <div>
          <div className="lbl">Latest tyre purchase</div>
          {(intelligence.latest_tyre_purchases ?? []).length ? (
            <ul>
              {intelligence.latest_tyre_purchases.map((line) => (
                <li key={line.line_id}>
                  {line.quantity} × {line.brand_name || "No brand"} {line.pattern || "No pattern"} {line.size || "No size"} · {line.invoice_number} · {shortDate(line.bill_date)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="note">No tyre purchase recorded.</p>
          )}
        </div>
        <HistoryList
          label="Vehicles"
          rows={(intelligence.vehicles ?? []).map(
            (vehicle) => `${vehicle.vehicle_no}${vehicle.model ? ` · ${vehicle.model}` : ""}${vehicle.size ? ` · ${vehicle.size}` : ""}`,
          )}
        />
        <div>
          <div className="lbl">Service entries</div>
          {(intelligence.service_history ?? []).length ? (
            <ul>
              {intelligence.service_history.map((row) => (
                <li key={row.name}>
                  {row.name} · {row.service_entries} service entries
                  {row.count_basis === "service_lines" ? "" : ` · ${row.count_basis}`}
                </li>
              ))}
            </ul>
          ) : (
            <p className="note">No service entries recorded.</p>
          )}
        </div>
      </div>

      <div className="brec">
        <div className="lbl">Product recommendations</div>
        {missingSize || !(intelligence.product_recommendations ?? []).length ? (
          <p className="note">
            {missingSize
              ? "No available product recommendations until a size is chosen."
              : "No available product recommendations for the chosen size."}
          </p>
        ) : (
          intelligence.product_recommendations.map((product) => (
            <div key={product.product_id} className="brc">
              <div className="brk">{product.stock ?? "–"}</div>
              <div>
                <div className="t">
                  {product.brand_name} {product.pattern} {product.size}
                </div>
                <div className="note">
                  {priceLabel(product.selling)} · {stockLabel(product.stock)} · {basisLabel(product.basis)}
                </div>
                <div className="note">{product.reason}</div>
                {evidenceText(product.evidence) ? <div className="note">{evidenceText(product.evidence)}</div> : null}
              </div>
            </div>
          ))
        )}
      </div>

      <div className="brec">
        <div className="lbl">Unavailable preferred products</div>
        {(intelligence.unavailable_preferred_products ?? []).length ? (
          intelligence.unavailable_preferred_products.map((product) => (
            <div key={product.product_id} className="brc">
              <div className="brk">–</div>
              <div>
                <div className="t">
                  Unavailable · {product.brand_name} {product.pattern} {product.size}
                </div>
                <div className="note">
                  {priceLabel(product.selling)} · {stockLabel(product.stock)}
                </div>
                <div className="note">{product.reason || "This preferred product is unavailable."}</div>
                {evidenceText(product.evidence) ? <div className="note">{evidenceText(product.evidence)}</div> : null}
              </div>
            </div>
          ))
        ) : (
          <p className="note">No unavailable preferred products.</p>
        )}
      </div>

      <div className="brec">
        <div className="lbl">Service recommendations</div>
        <p className="note">Conditional means billing still decides the charge. Recorded history is not a future entitlement.</p>
        {(intelligence.service_recommendations ?? []).length ? (
          <ul>
            {intelligence.service_recommendations.map((row) => (
              <li key={`${row.name}-${row.category ?? row.basis}`}>
                <b>{row.name}</b> · {chargeLabel(row.charge, row.category)}
                {row.category ? ` · ${row.category.replaceAll("_", " ")}` : ""}
                <div className="note">{row.reason}</div>
                {evidenceText(row.evidence) ? <div className="note">{evidenceText(row.evidence)}</div> : null}
              </li>
            ))}
          </ul>
        ) : (
          <p className="note">No service recommendations.</p>
        )}
      </div>
    </>
  )
}

function HistoryList({ label, rows }: { label: string; rows: string[] }) {
  return (
    <div>
      <div className="lbl">{label}</div>
      {rows.length ? (
        <ul>
          {rows.map((row) => (
            <li key={row}>{row}</li>
          ))}
        </ul>
      ) : (
        <p className="note">None recorded.</p>
      )}
    </div>
  )
}
