import {
  Activity,
  ArrowRight,
  CircleAlert,
  CloudSun,
  Droplets,
  Sun,
  Thermometer,
  Wind,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import EmptyState from '../components/app/EmptyState.jsx'
import MetricCard from '../components/app/MetricCard.jsx'
import { resourcePages } from '../data/resourcePages.js'

const sensorReadouts = [
  { label: 'Soil moisture', icon: Droplets },
  { label: 'Temperature', icon: Thermometer },
  { label: 'Relative humidity', icon: Wind },
  { label: 'Light intensity', icon: Sun },
  { label: 'Vapor pressure deficit', icon: CloudSun },
  { label: 'Dew point', icon: Activity },
]

export default function ResourcePage({ resource }) {
  const page = resourcePages[resource]
  const Icon = page.icon

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[0.65rem] font-extrabold uppercase tracking-[0.17em] text-emerald-800">
            EdgeCrop workspace
          </p>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.04em] text-forest-950 sm:text-3xl">
            {page.title}
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-forest-700/65">
            {page.description}
          </p>
        </div>
        <button
          type="button"
          disabled
          title={`Unavailable: the backend does not expose a ${page.title.toLowerCase()} API.`}
          className="inline-flex h-10 w-fit cursor-not-allowed items-center gap-2 rounded-xl border border-forest-900/10 bg-white px-4 text-sm font-bold text-forest-700/45"
        >
          <Icon size={16} aria-hidden="true" />
          {page.action}
        </button>
      </section>

      {resource === 'sensors' && (
        <section className="rounded-2xl border border-forest-900/[0.07] bg-white p-5 shadow-[0_14px_36px_-30px_rgba(16,54,38,0.55)] sm:p-6">
          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <h2 className="font-display text-lg font-bold text-forest-950">Environmental measurements</h2>
              <p className="mt-1 text-xs text-forest-700/55">No live values are shown until sensor readings are available.</p>
            </div>
            <span className="inline-flex w-fit items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-[0.68rem] font-bold text-amber-800">
              <span className="size-1.5 rounded-full bg-amber-500" />
              No sensor feed
            </span>
          </div>
          <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {sensorReadouts.map(({ label, icon }) => (
              <MetricCard
                key={label}
                icon={icon}
                label={label}
                value="—"
                status="Unavailable"
                statusTone="warning"
                detail="No sensor-reading endpoint is available."
              />
            ))}
          </div>
        </section>
      )}

      <section className="overflow-hidden rounded-2xl border border-forest-900/[0.07] bg-white shadow-[0_8px_24px_-22px_rgba(16,54,38,0.3)]">
        <div className="flex items-center gap-2 border-b border-forest-900/[0.07] px-5 py-4">
          <CircleAlert size={16} className="text-amber-700" aria-hidden="true" />
          <span className="text-xs font-bold text-amber-800">Live data unavailable</span>
        </div>
        <EmptyState
          icon={Icon}
          title={page.emptyTitle}
          description={page.emptyDescription}
        />
      </section>

      <Link
        to="/app"
        className="inline-flex items-center gap-2 text-sm font-bold text-emerald-800 transition hover:gap-3"
      >
        Return to overview <ArrowRight size={15} aria-hidden="true" />
      </Link>
    </div>
  )
}
