import { useEffect, useMemo, useState } from "react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts"
import { useAuth } from "../../auth/AuthContext"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchAnalytics, logAnalyticsCall } from "../../services/analytics"
import type { AnalyticsBoard, AnalyticsTab, MarginPoint } from "../../types/analytics"
import { errorMessage } from "../../utils/errors"
import { percent, rupees } from "../Products/productsView"

const FULL_TABS: { id: AnalyticsTab; label: string }[] = [
  { id: "profit", label: "Profitability" },
  { id: "sales", label: "Sales" },
  { id: "customers", label: "Customers" },
  { id: "stock", label: "Stock" },
  { id: "service", label: "Service" },
]
const PERIODS = [
  ["mtd", "This month"],
  ["lm", "Last month"],
  ["qtr", "This quarter"],
  ["fy", "This FY"],
  ["l12", "Last 12 months"],
  ["custom", "Custom"],
] as const
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
const OUTCOMES = ["Booked visit", "Interested", "Not now", "No answer"]
const CALL_TYPES = ["all", "Back in stock", "Gone quiet", "Tyre replacement"]

function monthValue(day: Date): string {
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}`
}

function monthBounds(from: string, to: string): { start: string; end: string } {
  const [fromYear, fromMonth] = from.split("-").map(Number)
  const [toYear, toMonth] = to.split("-").map(Number)
  const startYear = from <= to ? fromYear : toYear
  const startMonth = from <= to ? fromMonth : toMonth
  const endYear = from <= to ? toYear : fromYear
  const endMonth = from <= to ? toMonth : fromMonth
  const last = new Date(endYear, endMonth, 0).getDate()
  return {
    start: `${startYear}-${String(startMonth).padStart(2, "0")}-01`,
    end: `${endYear}-${String(endMonth).padStart(2, "0")}-${String(last).padStart(2, "0")}`,
  }
}

export function AnalyticsPage() {
  useDocumentTitle("Analytics")
  const { user } = useAuth()
  const full = user?.capabilities.analytics_scope === "full"
  const tabs = full ? FULL_TABS : FULL_TABS.filter((tab) => tab.id === "stock")
  const [picked, setPicked] = useState<AnalyticsTab | null>(null)
  const tab: AnalyticsTab = picked ?? (full ? "profit" : "stock")
  const [period, setPeriod] = useState("fy")
  const [fromMonth, setFromMonth] = useState(monthValue(new Date()))
  const [toMonth, setToMonth] = useState(monthValue(new Date()))
  const [brand, setBrand] = useState("all")
  const [size, setSize] = useState("all")
  const [weekday, setWeekday] = useState("all")
  const [board, setBoard] = useState<AnalyticsBoard | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [trend, setTrend] = useState<"month" | "quarter">("month")
  const [showMonths, setShowMonths] = useState(false)
  const [mtView, setMtView] = useState<"brand" | "size" | "sku">("brand")
  const [openBrand, setOpenBrand] = useState<string | null>(null)
  const [showSizes, setShowSizes] = useState(false)
  const [stockFilter, setStockFilter] = useState("all")
  const [locationId, setLocationId] = useState("all")
  const [showSkus, setShowSkus] = useState(false)
  const [showStockSizes, setShowStockSizes] = useState(false)
  const [callFilter, setCallFilter] = useState("all")
  const [showCalls, setShowCalls] = useState(false)

  const query = useMemo(() => {
    const custom = period === "custom" ? monthBounds(fromMonth, toMonth) : undefined
    return {
      tab,
      period,
      start: custom?.start,
      end: custom?.end,
      brand,
      size: tab === "sales" ? size : "all",
      weekday: tab === "sales" ? weekday : "all",
    }
  }, [tab, period, fromMonth, toMonth, brand, size, weekday])

  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    setLoading(true)
    fetchAnalytics(query)
      .then((next) => {
        if (controller.signal.aborted) return
        setBoard(next)
        setProblem(null)
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setProblem(errorMessage(error, "Analytics could not be loaded."))
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [query, user])

  const showBrand = tab === "profit" || tab === "sales" || tab === "stock"
  const label = [
    board?.period.label ?? "This FY",
    showBrand && brand !== "all" ? board?.brands.find((row) => row.code === brand)?.name ?? brand : "",
    tab === "sales" && size !== "all" ? size : "",
    tab === "sales" && weekday !== "all" ? weekday : "",
  ]
    .filter(Boolean)
    .join(" · ")

  return (
    <div>
      <div className="subtabs">
        {tabs.map((item) => (
          <button key={item.id} type="button" className={tab === item.id ? "on" : ""} onClick={() => setPicked(item.id)}>
            {item.label}
          </button>
        ))}
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="form" style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          <label>
            Period
            <select aria-label="Period" value={period} onChange={(event) => setPeriod(event.target.value)}>
              {PERIODS.map(([key, name]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          {period === "custom" ? (
            <>
              <label>
                From month
                <input aria-label="From month" type="month" value={fromMonth} onChange={(event) => setFromMonth(event.target.value)} />
              </label>
              <label>
                To month
                <input aria-label="To month" type="month" value={toMonth} onChange={(event) => setToMonth(event.target.value)} />
              </label>
            </>
          ) : null}
          {showBrand ? (
            <label>
              Brand
              <select aria-label="Brand" value={brand} onChange={(event) => setBrand(event.target.value)}>
                <option value="all">All brands</option>
                {(board?.brands ?? []).map((row) => (
                  <option key={row.code} value={row.code}>
                    {row.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {tab === "sales" ? (
            <>
              <label>
                Size
                <select aria-label="Size" value={size} onChange={(event) => setSize(event.target.value)}>
                  <option value="all">All sizes</option>
                  {(board?.sizes ?? []).map((row) => (
                    <option key={row} value={row}>
                      {row}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Day of week
                <select aria-label="Day of week" value={weekday} onChange={(event) => setWeekday(event.target.value)}>
                  <option value="all">All days</option>
                  {WEEKDAYS.map((day) => (
                    <option key={day} value={day}>
                      {day}
                    </option>
                  ))}
                </select>
              </label>
            </>
          ) : null}
        </div>
        <p className="note" style={{ marginTop: 8 }}>
          Showing <b>{label}</b>
        </p>
      </div>
      {loading ? <p className="note">Loading analytics…</p> : null}
      {problem ? <p className="note">{problem}</p> : null}
      {!loading && !problem && board?.tab === tab && board.empty ? <p className="empty">No records in this period.</p> : null}
      {!loading && !problem && board?.tab === "profit" && tab === "profit" && board.profit ? (
        <ProfitPanel board={board} showMonths={showMonths} onToggleMonths={() => setShowMonths((value) => !value)} mtView={mtView} onMtView={setMtView} openBrand={openBrand} onOpenBrand={setOpenBrand} showSizes={showSizes} onShowSizes={() => setShowSizes((value) => !value)} />
      ) : null}
      {!loading && !problem && board?.tab === "sales" && tab === "sales" && board.sales ? <SalesPanel board={board} trend={trend} onTrend={setTrend} /> : null}
      {!loading && !problem && board?.tab === "customers" && tab === "customers" && board.customers ? (
        <CustomersPanel
          board={board}
          callFilter={callFilter}
          onCallFilter={setCallFilter}
          showCalls={showCalls}
          onShowCalls={() => setShowCalls((value) => !value)}
          onLogged={() => {
            fetchAnalytics(query).then(setBoard).catch((error: unknown) => setProblem(errorMessage(error, "Analytics could not be loaded.")))
          }}
        />
      ) : null}
      {!loading && !problem && board?.tab === "stock" && tab === "stock" && board.stock ? (
        <StockPanel
          board={board}
          stockFilter={stockFilter}
          onStockFilter={setStockFilter}
          locationId={locationId}
          onLocation={setLocationId}
          showSkus={showSkus}
          onShowSkus={() => setShowSkus((value) => !value)}
          showStockSizes={showStockSizes}
          onShowStockSizes={() => setShowStockSizes((value) => !value)}
        />
      ) : null}
      {!loading && !problem && board?.tab === "service" && tab === "service" && board.service ? <ServicePanel board={board} /> : null}
    </div>
  )
}

function ProfitPanel({
  board,
  showMonths,
  onToggleMonths,
  mtView,
  onMtView,
  openBrand,
  onOpenBrand,
  showSizes,
  onShowSizes,
}: {
  board: AnalyticsBoard
  showMonths: boolean
  onToggleMonths: () => void
  mtView: "brand" | "size" | "sku"
  onMtView: (view: "brand" | "size" | "sku") => void
  openBrand: string | null
  onOpenBrand: (code: string | null) => void
  showSizes: boolean
  onShowSizes: () => void
}) {
  const profit = board.profit!
  const points = profit.points[mtView]
  const sizes = showSizes ? profit.sizes : profit.sizes.slice(0, 12)
  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="lbl">{board.period.label}</div>
        <p style={{ fontSize: 15, marginTop: 4 }}>{profit.lead}</p>
      </div>
      <div className="card" style={{ marginBottom: 18 }}>
        <h3>
          Profitability by month <small>last 12 months · {board.filters.brand === "all" ? "all brands" : board.filters.brand}</small>
          <button type="button" className="btn ghost sm" onClick={onToggleMonths}>
            {showMonths ? "Hide table" : "Show table"}
          </button>
        </h3>
        <div style={{ height: 280 }}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={profit.months}>
              <CartesianGrid stroke="#e6e8f1" />
              <XAxis dataKey="month" />
              <YAxis yAxisId="left" />
              <YAxis yAxisId="right" orientation="right" tickFormatter={(value: number) => `${Math.round(value * 100)}%`} />
              <Tooltip />
              <Bar yAxisId="left" dataKey="true_margin" name="True margin (₹)" fill="#2563eb" />
              <Line yAxisId="right" dataKey="margin_pct" name="Margin %" stroke="#8b4ccf" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        {showMonths ? (
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th>Month</th>
                  <th className="n">Tyres</th>
                  <th className="n">Sales</th>
                  <th className="n">Bill margin</th>
                  <th className="n">+ After-bill</th>
                  <th className="n">+ Schemes</th>
                  <th className="n">− Free service</th>
                  <th className="n">True margin</th>
                  <th className="n">Margin %</th>
                </tr>
              </thead>
              <tbody>
                {profit.months
                  .slice()
                  .reverse()
                  .map((row) => (
                    <tr key={row.month}>
                      <td>
                        <b>{row.month}</b>
                        {row.partial ? <span className="note"> so far</span> : null}
                      </td>
                      <td className="n">{row.units}</td>
                      <td className="n">{rupees(row.sales)}</td>
                      <td className="n">{rupees(row.bill_margin ?? 0)}</td>
                      <td className="n">{rupees(row.after ?? 0)}</td>
                      <td className="n">{rupees(row.schemes ?? 0)}</td>
                      <td className="n">{rupees(-(row.free_service ?? 0))}</td>
                      <td className="n">
                        <b>{rupees(row.true_margin ?? 0)}</b>
                      </td>
                      <td className="n">{percent(row.margin_pct ?? 0)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
      {board.see_cost ? (
        <div className="card" style={{ marginBottom: 18 }}>
          <h3>
            Margin × turns <small>{board.period.label}</small>
          </h3>
          <div className="seg">
            {(["brand", "size", "sku"] as const).map((view) => (
              <button key={view} type="button" className={mtView === view ? "on" : ""} onClick={() => onMtView(view)}>
                {view === "brand" ? "Brands" : view === "size" ? "Sizes" : "Brand × size"}
              </button>
            ))}
          </div>
          <MarginChart points={points} />
        </div>
      ) : null}
      <div className="card">
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Brand</th>
                <th className="n">Tyres</th>
                <th className="n">Sales</th>
                <th className="n">Bill margin</th>
                <th className="n">+ After-bill</th>
                <th className="n">+ Schemes</th>
                <th className="n">− Free service</th>
                <th className="n">True margin</th>
                <th className="n">True margin %</th>
                <th className="n">vs LY</th>
                <th className="n">Return on stock a year</th>
              </tr>
            </thead>
            <tbody>
              {profit.brands.length === 0 ? (
                <tr>
                  <td colSpan={11} className="empty">
                    No tyres sold in this period.
                  </td>
                </tr>
              ) : null}
              {profit.brands.map((row) => (
                <BrandRows key={row.brand_code} row={row} open={openBrand === row.brand_code} onOpen={() => onOpenBrand(openBrand === row.brand_code ? null : row.brand_code)} />
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td>All brands</td>
                <td className="n">{profit.totals.units}</td>
                <td className="n">{rupees(profit.totals.sales)}</td>
                <td className="n">{rupees(profit.brands.reduce((sum, row) => sum + (row.bill_margin ?? 0), 0))}</td>
                <td className="n">{rupees(profit.brands.reduce((sum, row) => sum + (row.after ?? 0), 0))}</td>
                <td className="n">{rupees(profit.brands.reduce((sum, row) => sum + (row.schemes ?? 0), 0))}</td>
                <td className="n">{rupees(-profit.brands.reduce((sum, row) => sum + (row.free_service ?? 0), 0))}</td>
                <td className="n">{rupees(profit.totals.true_margin ?? 0)}</td>
                <td className="n">{profit.totals.sales ? percent((profit.totals.true_margin ?? 0) / profit.totals.sales) : "—"}</td>
                <td />
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="note">Bill margin = selling price − landing cost on the bill (counter discounts already inside). After-bill = SKU incentives, quarterly, yearly and special discounts from the price grid. Schemes = payouts earned or on pace. Return on stock = true margin % × stock turns. Click a brand for the steps. Last year compares with the same dates a year earlier when those bills exist.</p>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>
          Profitability by size <small>{board.period.label} · margin after brand discounts and SKU incentives, before scheme payouts</small>
        </h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Size</th>
                <th className="n">Tyres sold</th>
                <th className="n">Sales</th>
                <th>Margin</th>
                <th className="n">Margin %</th>
                <th className="n">Per tyre</th>
                <th className="n">Share of margin</th>
              </tr>
            </thead>
            <tbody>
              {sizes.length === 0 ? (
                <tr>
                  <td colSpan={7} className="empty">
                    No tyres sold in this period.
                  </td>
                </tr>
              ) : null}
              {sizes.map((row) => (
                <tr key={row.size}>
                  <td>
                    <b>{row.size}</b>
                  </td>
                  <td className="n">{row.units}</td>
                  <td className="n">{rupees(row.sales)}</td>
                  <td>{rupees(row.margin ?? 0)}</td>
                  <td className="n">{percent(row.margin_pct ?? 0)}</td>
                  <td className="n">{rupees(row.per_tyre ?? 0)}</td>
                  <td className="n">{percent(row.share ?? 0, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {profit.sizes.length > 12 ? (
          <button type="button" className="btn ghost sm" onClick={onShowSizes}>
            {showSizes ? "Show top 12" : `Show all ${profit.sizes.length} sizes`}
          </button>
        ) : null}
      </div>
      {profit.schemes.length ? (
        <div className="card" style={{ marginTop: 16 }}>
          <h3>Scheme progress</h3>
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th>Scheme</th>
                  <th>Brand</th>
                  <th className="n">Achieved</th>
                  <th className="n">Target</th>
                  <th className="n">Accrued this period</th>
                </tr>
              </thead>
              <tbody>
                {profit.schemes.map((row) => (
                  <tr key={row.id}>
                    <td>{row.name}</td>
                    <td>{row.brand_name}</td>
                    <td className="n">{row.achieved}</td>
                    <td className="n">{row.target}</td>
                    <td className="n">{rupees(row.accrued)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function BrandRows({ row, open, onOpen }: { row: NonNullable<AnalyticsBoard["profit"]>["brands"][number]; open: boolean; onOpen: () => void }) {
  return (
    <>
      <tr className="click" onClick={onOpen}>
        <td>
          <b>{row.brand_name}</b>
        </td>
        <td className="n">{row.units}</td>
        <td className="n">{rupees(row.sales)}</td>
        <td className="n">{rupees(row.bill_margin ?? 0)}</td>
        <td className="n">{rupees(row.after ?? 0)}</td>
        <td className="n">{rupees(row.schemes ?? 0)}</td>
        <td className="n">{rupees(-(row.free_service ?? 0))}</td>
        <td className="n">
          <b>{rupees(row.true_margin ?? 0)}</b>
        </td>
        <td className="n">
          <b>{percent(row.margin_pct ?? 0)}</b>
        </td>
        <td className="n">{row.vs_ly_pts == null ? "—" : `${row.vs_ly_pts >= 0 ? "+" : ""}${row.vs_ly_pts.toFixed(1)} pts`}</td>
        <td className="n">
          <b>{Math.round((row.return_on_stock ?? 0) * 100)}%</b>
          <div className="note">
            {percent(row.margin_pct ?? 0, 0)} × {(row.turns ?? 0).toFixed(1)}
          </div>
        </td>
      </tr>
      {open ? (
        <tr>
          <td colSpan={11}>
            <p className="note">
              Sales {rupees(row.sales)} · Landing cost on bill {rupees(row.sales - (row.bill_margin ?? 0))} · Bill margin {rupees(row.bill_margin ?? 0)} · After-bill {rupees(row.after ?? 0)} · Schemes {rupees(row.schemes ?? 0)} · Free service {rupees(row.free_service ?? 0)} · True margin {rupees(row.true_margin ?? 0)}
            </p>
            <p className="note">
              Stock held: {rupees(row.stock_value ?? 0)} · Complaints: {row.complaints}
            </p>
          </td>
        </tr>
      ) : null}
    </>
  )
}

function MarginChart({ points }: { points: MarginPoint[] }) {
  if (!points.length) return <p className="empty">No stock and sales to plot in this period.</p>
  return (
    <div style={{ height: 360 }}>
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart>
          <CartesianGrid stroke="#e6e8f1" />
          <XAxis type="number" dataKey="turns" name="Turns" unit="×" />
          <YAxis type="number" dataKey="margin" name="Margin" tickFormatter={(value: number) => `${Math.round(value * 100)}%`} />
          <ZAxis type="number" dataKey="sales" range={[60, 400]} />
          <Tooltip cursor={{ strokeDasharray: "3 3" }} />
          <Scatter data={points} fill="#2563eb" />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  )
}

function SalesPanel({ board, trend, onTrend }: { board: AnalyticsBoard; trend: "month" | "quarter"; onTrend: (value: "month" | "quarter") => void }) {
  const sales = board.sales!
  const rows = trend === "month" ? sales.months : sales.quarters
  return (
    <div>
      <div className="kpis">
        <div className="kpi">
          <div className="lbl">Tyres sold</div>
          <div className="v">{sales.tyres}</div>
          <div className="s">{sales.bills} bills</div>
        </div>
        <div className="kpi">
          <div className="lbl">Tyre sales</div>
          <div className="v">{rupees(sales.tyre_sales)}</div>
          <div className="s">before GST · GST {rupees(sales.gst)} · collected {rupees(sales.collected)}</div>
        </div>
        <div className="kpi">
          <div className="lbl">True margin</div>
          <div className="v">{board.see_cost ? rupees(sales.true_margin ?? 0) : "—"}</div>
          <div className="s">{board.see_cost ? `${percent(sales.margin_pct ?? 0)} after brand discounts and incentives` : "hidden for this role"}</div>
        </div>
        <div className="kpi">
          <div className="lbl">Average price</div>
          <div className="v">{rupees(sales.average_price)}</div>
          <div className="s">per tyre</div>
        </div>
      </div>
      <div className="card">
        <h3>
          {trend === "quarter" ? "Quarter-wise" : "Month-wise"} sales <small>last 12 months</small>
          <button type="button" className={trend === "month" ? "on" : ""} onClick={() => onTrend("month")}>
            Month
          </button>
          <button type="button" className={trend === "quarter" ? "on" : ""} onClick={() => onTrend("quarter")}>
            Quarter
          </button>
        </h3>
        <div style={{ height: 220 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows}>
              <CartesianGrid stroke="#e6e8f1" />
              <XAxis dataKey="label" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="sales" name="Tyre sales (₹)" fill="#2563eb" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>{trend === "quarter" ? "Quarter" : "Month"}</th>
                <th className="n">Tyres</th>
                <th className="n">Sales</th>
                <th className="n">True margin</th>
                <th className="n">Avg price</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <td>
                    {row.label}
                    {"partial" in row && row.partial ? " *" : ""}
                  </td>
                  <td className="n">{row.tyres}</td>
                  <td className="n">
                    <b>{rupees(row.sales)}</b>
                  </td>
                  <td className="n">{row.margin_pct == null ? "—" : percent(row.margin_pct)}</td>
                  <td className="n">{row.avg_price == null ? "—" : rupees(row.avg_price)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="grid g2" style={{ marginTop: 16 }}>
        <div className="card">
          <h3>Tyres sold by day of week</h3>
          {sales.weekdays.map((row) => (
            <div key={row.day} className="row">
              <span>{row.day}</span>
              <b>{row.tyres} tyres</b>
            </div>
          ))}
        </div>
        <div className="card">
          <h3>
            Sales lost <small>why customers walked away · {board.period.label}</small>
          </h3>
          {sales.lost.length === 0 ? <p className="note">None recorded.</p> : null}
          {sales.lost.map((row) => (
            <div key={row.reason} className="row">
              <span>{row.reason}</span>
              <b>
                {rupees(row.value)} <span className="note">{row.count} times</span>
              </b>
            </div>
          ))}
        </div>
      </div>
      <div className="grid g2" style={{ marginTop: 16 }}>
        <SalesTable title="By size" rows={sales.by_size.map((row) => ({ label: row.size, ...row }))} seeCost={board.see_cost} />
        <SalesTable title="By brand" rows={sales.by_brand.map((row) => ({ label: row.brand_name, ...row }))} seeCost={board.see_cost} />
      </div>
    </div>
  )
}

function SalesTable({
  title,
  rows,
  seeCost,
}: {
  title: string
  rows: { label: string; tyres: number; sales: number; share: number; margin_pct: number | null; stock: number }[]
  seeCost: boolean
}) {
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th />
              <th className="n">Tyres</th>
              <th className="n">Sales</th>
              <th className="n">Share</th>
              {seeCost ? <th className="n">True margin</th> : null}
              <th className="n">In stock</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={6} className="empty">
                  No tyres sold in this period.
                </td>
              </tr>
            ) : null}
            {rows.map((row) => (
              <tr key={row.label}>
                <td>{row.label}</td>
                <td className="n">{row.tyres}</td>
                <td className="n">{rupees(row.sales)}</td>
                <td className="n">{percent(row.share, 0)}</td>
                {seeCost ? <td className="n">{row.margin_pct == null ? "—" : percent(row.margin_pct)}</td> : null}
                <td className="n">{row.stock}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function CustomersPanel({
  board,
  callFilter,
  onCallFilter,
  showCalls,
  onShowCalls,
  onLogged,
}: {
  board: AnalyticsBoard
  callFilter: string
  onCallFilter: (value: string) => void
  showCalls: boolean
  onShowCalls: () => void
  onLogged: () => void
}) {
  const customers = board.customers!
  const calls = customers.to_call.filter((row) => callFilter === "all" || row.type === callFilter)
  const shown = showCalls ? calls : calls.slice(0, 10)
  return (
    <div>
      <div className="kpis">
        <div className="kpi">
          <div className="lbl">Tyre customers</div>
          <div className="v">{customers.customers}</div>
          <div className="s">{customers.bills} bills</div>
        </div>
        <div className="kpi">
          <div className="lbl">New</div>
          <div className="v">{customers.new}</div>
          <div className="s">first bill with us</div>
        </div>
        <div className="kpi">
          <div className="lbl">Came back</div>
          <div className="v">{customers.returning} customers</div>
          <div className="s">
            {percent(customers.returning_share, 0)} of sales ({rupees(customers.returning_sales)} of {rupees(customers.sales)})
          </div>
        </div>
      </div>
      <div className="grid g2" style={{ marginBottom: 18 }}>
        <div className="card">
          <h3>
            Customers each month <small>new vs coming back · last 12 months</small>
          </h3>
          <div style={{ height: 180 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={customers.months}>
                <CartesianGrid stroke="#e6e8f1" />
                <XAxis dataKey="label" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="returning" name="Coming back" fill="#8b4ccf" />
                <Bar dataKey="new" name="New" fill="#2563eb" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>
            By customer type <small>{board.period.label}</small>
          </h3>
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th />
                  <th className="n">Customers</th>
                  <th className="n">Sales</th>
                  <th className="n">Share</th>
                  <th className="n">Avg spend</th>
                  <th className="n">Came back</th>
                </tr>
              </thead>
              <tbody>
                {customers.segments.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="empty">
                      No customers billed in this period.
                    </td>
                  </tr>
                ) : null}
                {customers.segments.map((row) => (
                  <tr key={row.segment}>
                    <td>
                      <b>{row.segment}</b>
                    </td>
                    <td className="n">{row.customers}</td>
                    <td className="n">{rupees(row.sales)}</td>
                    <td className="n">{percent(row.share, 0)}</td>
                    <td className="n">{rupees(row.avg_spend)}</td>
                    <td className="n">{percent(row.returned, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="card" style={{ marginBottom: 18 }}>
        <h3>
          What customers buy and spend <small>{board.period.label} · tyre bills and service bills, before GST</small>
        </h3>
        <div className="kpis">
          <div className="kpi">
            <div className="lbl">Avg spend per customer</div>
            <div className="v">{rupees(customers.avg_spend)}</div>
            <div className="s">{customers.customers} customers</div>
          </div>
          <div className="kpi">
            <div className="lbl">Avg tyre bill</div>
            <div className="v">{rupees(customers.avg_tyre_bill)}</div>
          </div>
          <div className="kpi">
            <div className="lbl">Avg service bill</div>
            <div className="v">{rupees(customers.avg_service_bill)}</div>
          </div>
          <div className="kpi">
            <div className="lbl">Visits per customer</div>
            <div className="v">{customers.visits.toFixed(1)}</div>
          </div>
        </div>
        <div className="grid g2">
          {customers.mix.map((row) => (
            <div key={row.label} className="card">
              <div className="lbl">{row.label}</div>
              <b>{row.customers}</b>
              <div className="note">Avg spend {rupees(row.avg_spend)}</div>
            </div>
          ))}
        </div>
        <div className="lbl" style={{ margin: "16px 0 6px" }}>
          Customers by spend
        </div>
        {customers.bands.map((row) => (
          <div key={row.label} className="row">
            <span>{row.label}</span>
            <b>{row.customers}</b>
          </div>
        ))}
      </div>
      {board.complaints ? (
        <p className="note">
          Complaints in this period: {board.complaints.count}. Open {board.complaints.open}, resolved {board.complaints.resolved}. Complaints are not sales returns.
        </p>
      ) : null}
      <h2 className="sec">
        Customers to call <small>who may be due, as of today</small>
      </h2>
      <div className="card">
        <h3>
          Customers to call <small>back in stock, regulars gone quiet, tyre replacement</small>
        </h3>
        <div className="chips">
          {CALL_TYPES.map((type) => (
            <button key={type} type="button" className={callFilter === type ? "chip on" : "chip"} onClick={() => onCallFilter(type)}>
              {type === "all" ? "All" : type}
            </button>
          ))}
        </div>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Call for</th>
                <th>Customer</th>
                <th>Phone</th>
                <th>Vehicle</th>
                <th className="n">Visits</th>
                <th>Last visit</th>
                <th>Why</th>
                <th>Outcome</th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 ? (
                <tr>
                  <td colSpan={8} className="empty">
                    Nobody to call.
                  </td>
                </tr>
              ) : null}
              {shown.map((row) => (
                <tr key={row.call_key}>
                  <td>{row.type}</td>
                  <td>{row.name}</td>
                  <td>{row.phone || "Number unavailable"}</td>
                  <td>{row.vehicle}</td>
                  <td className="n">{row.visits || "—"}</td>
                  <td>{row.last_visit}</td>
                  <td>{row.why}</td>
                  <td>
                    {row.outcome ? (
                      row.outcome
                    ) : (
                      <select
                        aria-label={`Log call for ${row.name}`}
                        defaultValue=""
                        onChange={(event) => {
                          const outcome = event.target.value
                          if (!outcome) return
                          logAnalyticsCall(row.call_key, outcome).then(onLogged)
                        }}
                      >
                        <option value="">Log call…</option>
                        {OUTCOMES.map((outcome) => (
                          <option key={outcome}>{outcome}</option>
                        ))}
                      </select>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {calls.length > 10 ? (
          <button type="button" className="btn sm" onClick={onShowCalls}>
            {showCalls ? "Show fewer" : "Show more"}
          </button>
        ) : null}
      </div>
    </div>
  )
}

function StockPanel({
  board,
  stockFilter,
  onStockFilter,
  locationId,
  onLocation,
  showSkus,
  onShowSkus,
  showStockSizes,
  onShowStockSizes,
}: {
  board: AnalyticsBoard
  stockFilter: string
  onStockFilter: (value: string) => void
  locationId: string
  onLocation: (value: string) => void
  showSkus: boolean
  onShowSkus: () => void
  showStockSizes: boolean
  onShowStockSizes: () => void
}) {
  const stock = board.stock!
  const seeCost = board.see_cost
  const counts = {
    Ageing: stock.skus.filter((row) => row.status === "Ageing").length,
    Slow: stock.skus.filter((row) => row.status === "Slow").length,
    Overstock: stock.skus.filter((row) => row.status === "Overstock").length,
  }
  const filtered = stock.skus.filter((row) => {
    if (stockFilter !== "all" && row.status !== stockFilter) return false
    if (locationId !== "all" && !row.locations.some((location) => String(location.id) === locationId && location.quantity > 0)) return false
    return row.total > 0
  })
  const shown = showSkus ? filtered : filtered.slice(0, 15)
  const sizes = showStockSizes ? stock.by_size : stock.by_size.slice(0, 10)
  return (
    <div>
      {seeCost ? (
        <div className="kpis">
          <div className="kpi">
            <div className="lbl">Stock value</div>
            <div className="v">{rupees(stock.stock_value ?? 0)}</div>
            <div className="s">{stock.tyres} tyres at landing cost</div>
          </div>
          <div className="kpi">
            <div className="lbl">GMROI</div>
            <div className="v">₹{(stock.gmroi ?? 0).toFixed(2)}</div>
            <div className="s">gross margin a year for every ₹1 in stock</div>
          </div>
          <div className="kpi">
            <div className="lbl">Stock turns</div>
            <div className="v">{(stock.turns ?? 0).toFixed(1)}×</div>
            <div className="s">a year · {stock.cover_days ?? "—"} days of stock</div>
          </div>
          <div className="kpi">
            <div className="lbl">Older than 6 months</div>
            <div className="v">{rupees(stock.aged_value ?? 0)}</div>
            <div className="s">{percent(stock.aged_share ?? 0, 0)} of stock value</div>
          </div>
          <div className="kpi">
            <div className="lbl">Lost, no stock</div>
            <div className="v">{rupees(stock.lost_no_stock_value ?? 0)}</div>
            <div className="s">
              {stock.lost_no_stock_qty} tyres · {stock.lost_no_stock_customers} customers turned away
            </div>
          </div>
          <div className="kpi">
            <div className="lbl">Cost to hold stock</div>
            <div className="v">{rupees(stock.hold_cost ?? 0)} / mo</div>
            <div className="s">{stock.hold_per_tyre == null ? "—" : `${rupees(stock.hold_per_tyre)} per tyre held a month`}</div>
          </div>
        </div>
      ) : (
        <div className="kpis">
          <div className="kpi">
            <div className="lbl">Tyres in stock</div>
            <div className="v">{stock.tyres}</div>
            <div className="s">{stock.locations.map((location) => `${location.name} ${stock.skus.reduce((sum, row) => sum + (row.locations.find((item) => item.id === location.id)?.quantity ?? 0), 0)}`).join(" · ")}</div>
          </div>
          <div className="kpi">
            <div className="lbl">Ageing</div>
            <div className="v">{stock.ageing}</div>
            <div className="s">oldest lot over 6 months</div>
          </div>
        </div>
      )}
      <p className="note">
        Bought {stock.bought} tyres and sold {stock.sold} in {board.period.label}. Opening stock still on hand: {stock.opening_in_stock}. Current stock is not the same as purchases. Supplier orders placed {stock.orders.purchase_placed}, received {stock.orders.purchase_received}, outstanding {rupees(stock.orders.purchase_outstanding)}. Customer orders placed {stock.orders.customer_placed}, fulfilled {stock.orders.customer_fulfilled}.
      </p>
      {seeCost ? (
        <div className="card" style={{ marginBottom: 16 }}>
          <h3>
            Stock by brand <small>value today · turns and GMROI for {board.period.label}</small>
          </h3>
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th>Brand</th>
                  <th className="n">Tyres</th>
                  <th className="n">Value</th>
                  <th className="n">Days of stock</th>
                  <th className="n">Turns</th>
                  <th className="n">GMROI</th>
                  <th className="n">6+ months old</th>
                  <th className="n">Bought − sold</th>
                </tr>
              </thead>
              <tbody>
                {stock.brands.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="empty">
                      No stock on hand.
                    </td>
                  </tr>
                ) : null}
                {stock.brands.map((row) => (
                  <tr key={row.brand_code}>
                    <td>
                      <b>{row.brand_name}</b>
                    </td>
                    <td className="n">{row.tyres}</td>
                    <td className="n">{rupees(row.value)}</td>
                    <td className="n">{row.cover_days ?? "—"}</td>
                    <td className="n">{row.turns.toFixed(1)}×</td>
                    <td className="n">₹{row.gmroi.toFixed(2)}</td>
                    <td className="n">{rupees(row.aged_value)}</td>
                    <td className="n">{row.bought_minus_sold > 0 ? `+${row.bought_minus_sold}` : row.bought_minus_sold}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">GMROI = true margin for a year ÷ stock value at landing cost. Bought − sold above zero means stock is building up. Bought counts posted inward only.</p>
        </div>
      ) : null}
      {seeCost ? (
        <>
          <StockGroupTable title="By rim size" rows={stock.by_rim} seeCost={seeCost} />
          <StockGroupTable title="By size" rows={sizes} seeCost={seeCost} />
          {stock.by_size.length > 10 ? (
            <button type="button" className="btn ghost sm" onClick={onShowStockSizes}>
              {showStockSizes ? "Show top 10" : `Show all ${stock.by_size.length} sizes`}
            </button>
          ) : null}
        </>
      ) : null}
      <div className="row" style={{ marginBottom: 12 }}>
        <div className="chips">
          {["all", "Ageing", "Slow", "Overstock"].map((key) => (
            <button key={key} type="button" className={stockFilter === key ? "chip on" : "chip"} onClick={() => onStockFilter(key)}>
              {key === "all" ? "All" : `${key} · ${counts[key as keyof typeof counts]}`}
            </button>
          ))}
        </div>
        <select aria-label="Location" value={locationId} onChange={(event) => onLocation(event.target.value)}>
          <option value="all">All locations</option>
          {stock.locations.map((location) => (
            <option key={location.id} value={location.id}>
              {location.name}
            </option>
          ))}
        </select>
      </div>
      <div className="card">
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>SKU</th>
                {stock.locations.map((location) => (
                  <th key={location.id} className="n">
                    {location.name}
                  </th>
                ))}
                <th className="n">Total</th>
                <th>Oldest DOT</th>
                <th className="n">Age (days)</th>
                <th className="n">Sold 90 d</th>
                <th className="n">Days of cover</th>
                {seeCost ? <th className="n">Value</th> : null}
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 ? (
                <tr>
                  <td colSpan={12} className="empty">
                    Nothing matches these filters.
                  </td>
                </tr>
              ) : null}
              {shown.map((row) => (
                <tr key={row.product_id}>
                  <td>
                    {row.brand_name} {row.size}
                    <div className="note">{row.pattern}</div>
                  </td>
                  {stock.locations.map((location) => (
                    <td key={location.id} className="n">
                      {row.locations.find((item) => item.id === location.id)?.quantity || "·"}
                    </td>
                  ))}
                  <td className="n">
                    <b>{row.total}</b>
                  </td>
                  <td>{row.oldest_dot}</td>
                  <td className="n">{row.age_days}</td>
                  <td className="n">{row.sold_90}</td>
                  <td className="n">{row.cover_days ?? "—"}</td>
                  {seeCost ? <td className="n">{rupees(row.value ?? 0)}</td> : null}
                  <td>{row.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length > 15 ? (
          <button type="button" className="btn ghost sm" onClick={onShowSkus}>
            {showSkus ? "Show fewer" : `Show all ${filtered.length}`}
          </button>
        ) : null}
      </div>
    </div>
  )
}

function StockGroupTable({ title, rows, seeCost }: { title: string; rows: NonNullable<AnalyticsBoard["stock"]>["by_size"]; seeCost: boolean }) {
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3>{title}</h3>
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th />
              <th className="n">In stock</th>
              {seeCost ? <th className="n">Value</th> : null}
              <th className="n">Sold</th>
              <th className="n">Lost, no stock</th>
              <th className="n">Days of stock</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <td>
                  <b>{row.label}</b>
                </td>
                <td className="n">{row.tyres}</td>
                {seeCost ? <td className="n">{rupees(row.value ?? 0)}</td> : null}
                <td className="n">{row.sold}</td>
                <td className="n">{row.lost_qty ? `${row.lost_qty} tyres` : "—"}</td>
                <td className="n">{row.cover_days ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function ServicePanel({ board }: { board: AnalyticsBoard }) {
  const service = board.service!
  return (
    <div>
      <div className="kpis">
        <div className="kpi">
          <div className="lbl">Service revenue</div>
          <div className="v">{rupees(service.revenue)}</div>
          <div className="s">{service.prior_revenue == null ? "no bills in the same dates last year" : `${rupees(service.prior_revenue)} in the same dates last year`}</div>
        </div>
        <div className="kpi">
          <div className="lbl">Paid jobs</div>
          <div className="v">{service.paid_jobs}</div>
          <div className="s">{rupees(service.paid_value)}</div>
        </div>
        <div className="kpi">
          <div className="lbl">Free jobs</div>
          <div className="v">{service.free_jobs}</div>
          <div className="s">{rupees(service.free_value)} value given</div>
        </div>
        <div className="kpi">
          <div className="lbl">4-tyre sales</div>
          <div className="v">{service.four_tyre_bills}</div>
          <div className="s">{rupees(service.four_tyre_free)} free service</div>
        </div>
      </div>
      <div className="grid g2">
        <div className="card">
          <h3>Free service by reason</h3>
          {service.by_reason.length === 0 ? <p className="note">No free service in this period.</p> : null}
          {service.by_reason.map((row) => (
            <div key={row.reason} className="row">
              <span>{row.reason}</span>
              <b>
                {rupees(row.value)} <span className="note">{row.jobs} jobs</span>
              </b>
            </div>
          ))}
        </div>
        <div className="card">
          <h3>
            Free service by brand <small>given with tyre sales</small>
          </h3>
          {service.by_brand.length === 0 ? <p className="note">No free service given with tyre sales.</p> : null}
          {service.by_brand.map((row) => (
            <div key={row.brand_code} className="row">
              <span>{row.brand_name}</span>
              <b>{rupees(row.value)}</b>
            </div>
          ))}
        </div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Paid vs free by service</h3>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Service</th>
                <th className="n">Charged</th>
                <th className="n">Given free</th>
                <th>Free share</th>
              </tr>
            </thead>
            <tbody>
              {service.by_service.length === 0 ? (
                <tr>
                  <td colSpan={4} className="empty">
                    No service jobs in this period.
                  </td>
                </tr>
              ) : null}
              {service.by_service.map((row) => (
                <tr key={row.service}>
                  <td>{row.service}</td>
                  <td className="n">{rupees(row.charged)}</td>
                  <td className="n">{rupees(row.free)}</td>
                  <td>{percent(row.free / Math.max(1, row.free + row.charged), 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
