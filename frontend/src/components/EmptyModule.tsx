export function EmptyModule({ title, body }: { title: string; body: string }) {
  return (
    <section className="rounded-lg border border-dashed border-black/15 bg-white px-5 py-8">
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">{body}</p>
    </section>
  )
}
