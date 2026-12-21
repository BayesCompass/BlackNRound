import type { PurchaseHistory } from "../../types/billing"
import { rupees, shortDate } from "./billingMath"

export function PurchaseHistoryPanel({
  history,
  status,
  error,
}: {
  history: PurchaseHistory | null
  status: "idle" | "loading" | "ready" | "error"
  error: string | null
}) {
  return (
    <section className="card bill-history">
      <h3>
        Purchase history <small>saved invoices for this customer</small>
      </h3>
      {status === "idle" ? <p className="note">Select a customer to load previous invoices.</p> : null}
      {status === "loading" ? <p className="note">Loading purchase history…</p> : null}
      {status === "error" ? <p className="note">{error || "Purchase history could not be loaded."}</p> : null}
      {status === "ready" && history && history.total === 0 ? (
        <p className="note">This customer has no purchase history.</p>
      ) : null}
      {status === "ready" && history && history.bills.length > 0 ? (
        <div className="bill-invoices">
          {history.total > history.bills.length ? (
            <p className="note">
              Showing {history.bills.length} of {history.total} invoices.
            </p>
          ) : null}
          {history.bills.map((bill) => (
            <article key={bill.id} className="bill-invoice">
              <div className="row">
                <b>{bill.number}</b>
                <span className="note">{shortDate(bill.date)}</span>
                {bill.service_only ? <span className="pill">Service</span> : null}
                <span className="sp" />
                <span>{rupees(bill.total)}</span>
              </div>
              <div className="note">
                {bill.vehicle_no || "Vehicle not recorded"}
                {bill.model ? ` · ${bill.model}` : ""} · {bill.payment_mode} · paid {rupees(bill.paid_amount)}
              </div>
              {bill.lines.length ? (
                <ul>
                  {bill.lines.map((line) => (
                    <li key={line.id}>
                      {line.quantity} × {line.brand_name} {line.pattern} {line.size}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="note">No tyre items on this invoice.</p>
              )}
              {bill.services.length ? (
                <ul>
                  {bill.services.map((service) => (
                    <li key={`${bill.id}-${service.name}`}>
                      {service.name}
                      {service.free ? " · free" : ""} · {service.quantity}
                    </li>
                  ))}
                </ul>
              ) : null}
            </article>
          ))}
        </div>
      ) : null}
    </section>
  )
}
