type StatusTone = "neutral" | "good" | "bad"

const toneClass: Record<StatusTone, string> = {
  neutral: "text-stone-600",
  good: "text-emerald-800",
  bad: "text-red-800",
}

export function StatusRow({
  label,
  value,
  tone,
}: {
  label: string
  value: string
  tone: StatusTone
}) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-black/10 py-3 last:border-b-0">
      <dt className="text-sm text-stone-600">{label}</dt>
      <dd className={`text-sm font-medium ${toneClass[tone]}`}>{value}</dd>
    </div>
  )
}
