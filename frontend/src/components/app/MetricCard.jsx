export default function MetricCard({
  icon: Icon,
  label,
  detail,
  value = '—',
  status = 'Not available',
  statusTone = 'warning',
}) {
  const statusStyles =
    statusTone === 'success'
      ? 'ui-status-success'
      : statusTone === 'loading'
        ? 'ui-status-loading'
        : statusTone === 'error'
          ? 'ui-status-error'
          : 'ui-status-warning'

  return (
    <article className="ui-card group h-full p-5 transition duration-200 hover:-translate-y-0.5 hover:border-forest-800/20 hover:shadow-[0_18px_36px_-28px_rgba(16,42,32,0.3)]">
      <div className="flex items-center justify-between gap-3">
        <span className="grid size-11 place-items-center rounded-xl bg-sage-50 text-forest-900 ring-1 ring-forest-900/5">
          <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
        </span>
        <span className={`ui-status ${statusStyles}`}>
          {status}
        </span>
      </div>
      <p className="mt-5 text-sm font-semibold text-neutral-600">{label}</p>
      <p className="mt-1 font-display text-3xl font-bold tracking-tight text-forest-950">{value}</p>
      <p className="mt-2 min-h-10 text-xs leading-5 text-neutral-600">{detail}</p>
    </article>
  )
}
