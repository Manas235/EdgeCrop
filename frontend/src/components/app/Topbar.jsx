import {
  Bell,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  LoaderCircle,
  MapPin,
  Menu,
  RefreshCw,
} from 'lucide-react'
import { Link } from 'react-router-dom'

function HealthIndicator({ health, onRetry }) {
  const connected = health.status === 'connected'
  const checking = health.status === 'loading'
  const statusLabel = checking
    ? 'Checking connection'
    : connected
      ? 'Connected'
      : 'Disconnected'
  const statusTone = connected
    ? 'ui-status-success'
    : checking
      ? 'ui-status-loading'
      : 'ui-status-error'

  return (
    <div className="flex min-w-0 items-center gap-2">
      <span
        role="status"
        aria-live="polite"
        title={health.status === 'error' ? health.error : statusLabel}
        className={`ui-status min-h-9 px-3 text-xs ${statusTone}`}
      >
        {checking ? (
          <LoaderCircle size={14} className="animate-spin" aria-hidden="true" />
        ) : connected ? (
          <CheckCircle2 size={14} aria-hidden="true" />
        ) : (
          <CircleAlert size={14} aria-hidden="true" />
        )}
        <span className="hidden sm:inline">{statusLabel}</span>
        <span className="sm:hidden">
          {checking ? 'Checking' : connected ? 'Online' : 'Offline'}
        </span>
      </span>
      {health.status === 'error' && (
        <button
          type="button"
          onClick={onRetry}
          className="grid size-9 place-items-center rounded-full text-forest-700 transition-colors hover:bg-sage-100"
          aria-label="Retry backend health check"
          title="Retry backend health check"
        >
          <RefreshCw size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  )
}

export default function Topbar({
  title,
  health,
  onRetry,
  onMenu,
  farms,
  farmsStatus,
  selectedFarmId,
  onSelectFarm,
  mobileMenuOpen = false,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-white/95 px-4 py-3.5 backdrop-blur-xl sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-[1600px] flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onMenu}
            aria-expanded={mobileMenuOpen}
            aria-controls="workspace-sidebar"
            aria-label={mobileMenuOpen ? 'Close navigation' : 'Open navigation'}
            className="grid size-10 shrink-0 place-items-center rounded-xl border border-border bg-white text-forest-900 transition-colors hover:bg-sage-50 focus-visible:outline-forest-700 lg:hidden"
          >
            <Menu size={19} aria-hidden="true" />
          </button>
          <div className="min-w-0">
            <p className="hidden text-[0.64rem] font-extrabold uppercase tracking-[0.16em] text-forest-700 sm:block">
              EdgeCrop workspace
            </p>
            <h1 className="truncate font-display text-lg font-bold tracking-tight text-forest-950 sm:mt-0.5 sm:text-xl">
              {title}
            </h1>
          </div>
        </div>

        <div className="flex min-w-0 items-center justify-between gap-2 sm:justify-end sm:gap-3">
          <label className="relative flex min-w-0 flex-1 items-center gap-2 rounded-xl border border-border bg-white px-3 transition-colors focus-within:border-sage-500 focus-within:ring-2 focus-within:ring-sage-100 sm:flex-none">
            <MapPin size={16} className="shrink-0 text-forest-700" aria-hidden="true" />
            <span className="relative min-w-0 flex-1">
              <select
                disabled={farmsStatus !== 'success' || farms.length === 0}
                aria-label="Select farm"
                title={
                  farmsStatus === 'error'
                    ? 'Farm list unavailable'
                    : farms.length
                      ? 'Select an active farm'
                      : 'Add a farm to your account first'
                }
                className="h-10 w-full min-w-0 appearance-none bg-transparent py-1 pr-6 text-xs font-semibold text-forest-900 outline-none disabled:cursor-not-allowed disabled:text-neutral-600 sm:w-44"
                value={selectedFarmId}
                onChange={(event) => onSelectFarm(event.target.value)}
              >
                <option value="">
                  {farmsStatus === 'loading'
                    ? 'Loading farms…'
                    : farmsStatus === 'error'
                      ? 'Farm list unavailable'
                      : 'Select a farm'}
                </option>
                {farms.map((farm) => (
                  <option key={farm.id} value={farm.id}>
                    {farm.name}
                  </option>
                ))}
              </select>
              <ChevronDown
                size={14}
                className="pointer-events-none absolute right-0 top-1/2 -translate-y-1/2 text-forest-700/55"
                aria-hidden="true"
              />
            </span>
          </label>
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <HealthIndicator health={health} onRetry={onRetry} />
            <Link
              to="/app/alerts"
              aria-label="Open alerts"
              title="Alerts"
              className="grid size-10 shrink-0 place-items-center rounded-xl border border-border bg-white text-forest-800 transition-colors hover:border-sage-500 hover:bg-sage-50"
            >
              <Bell size={18} aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </header>
  )
}
