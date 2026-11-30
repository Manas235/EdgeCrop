import { CircleHelp } from 'lucide-react'

export default function EmptyState({
  icon: Icon = CircleHelp,
  title,
  description,
  action,
  compact = false,
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center px-5 text-center ${
        compact ? 'min-h-0 py-3' : 'min-h-64 py-10'
      }`}
    >
      <span className="grid size-14 place-items-center rounded-2xl bg-sage-50 text-forest-800 ring-1 ring-forest-900/5">
        <Icon size={24} strokeWidth={1.7} aria-hidden="true" />
      </span>
      <h3 className={`${compact ? 'mt-3 text-sm' : 'mt-5 text-lg'} font-display font-bold tracking-tight text-forest-950`}>
        {title}
      </h3>
      <p className={`mt-2 max-w-xl text-sm leading-6 text-neutral-600 ${compact ? 'max-w-lg' : ''}`}>
        {description}
      </p>
      {action && (
        <p className="mt-4 text-xs font-semibold text-neutral-600">
          “{action}” is unavailable until a matching backend API is implemented.
        </p>
      )}
    </div>
  )
}
