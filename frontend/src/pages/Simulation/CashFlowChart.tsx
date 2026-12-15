import { Bar, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import type { ForecastMonth } from "../../types/simulation"
import { shortRupee } from "./forecastForm"

const series = [
  { key: "moneyIn", label: "Money in", color: "#2563eb" },
  { key: "suppliers", label: "Paid to suppliers", color: "#d48806" },
  { key: "fixed", label: "Fixed expenses", color: "#56607a" },
  { key: "cash", label: "Cash + bank at month end", color: "#8b4ccf" },
] as const

export function CashFlowChart({ months }: { months: ForecastMonth[] }) {
  const rows = months.map((month) => ({
    name: month.name,
    moneyIn: month.money_in.likely,
    suppliers: -month.paid_to_suppliers.likely,
    fixed: -month.fixed_expenses,
    cash: month.closing_cash.likely,
  }))

  return (
    <figure aria-label="Cash flow by month">
      <div className="h-[280px] w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%" minWidth={320}>
          <ComposedChart data={rows} margin={{ top: 12, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="#e6e8f1" />
            <XAxis dataKey="name" tick={{ fill: "#6c7088", fontSize: 12 }} axisLine={false} tickLine={false} interval={0} />
            <YAxis width={72} tick={{ fill: "#6c7088", fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={shortRupee} />
            <ReferenceLine y={0} stroke="#23253a" strokeOpacity={0.35} />
            <Tooltip
              formatter={(value, name) => [shortRupee(signed(name, Number(value))), String(name)]}
              contentStyle={{ borderColor: "#e6e8f1", borderRadius: 10, fontSize: 12 }}
            />
            <Bar dataKey="moneyIn" name="Money in" fill="#2563eb" maxBarSize={28} radius={[3, 3, 0, 0]} />
            <Bar dataKey="suppliers" name="Paid to suppliers" stackId="out" fill="#d48806" maxBarSize={28} />
            <Bar dataKey="fixed" name="Fixed expenses" stackId="out" fill="#56607a" maxBarSize={28} radius={[0, 0, 3, 3]} />
            <Line
              dataKey="cash"
              name="Cash + bank at month end"
              stroke="#8b4ccf"
              strokeWidth={2.5}
              dot={(props: { cx?: number; cy?: number; payload?: { cash?: number } }) => {
                const { cx, cy, payload } = props
                if (cx == null || cy == null) {
                  return <g />
                }
                const negative = (payload?.cash ?? 0) < 0
                return <circle cx={cx} cy={cy} r={4} fill={negative ? "#d9365a" : "#8b4ccf"} />
              }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-2 text-xs text-[#6c7088]">
        {series.map((item) => (
          <span key={item.key} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: item.color }} />
            {item.label}
          </span>
        ))}
      </figcaption>
    </figure>
  )
}

function signed(name: unknown, value: number): number {
  if (name === "Paid to suppliers" || name === "Fixed expenses") {
    return -Math.abs(value)
  }
  return value
}
