import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  ArrowRight,
  Bell,
  Database,
  Map,
  RefreshCw,
  ScanSearch,
  Sprout,
} from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import EmptyState from '../components/app/EmptyState.jsx'
import MetricCard from '../components/app/MetricCard.jsx'
import {
  fetchDiseaseDetectionStatus,
  getApiErrorMessage,
} from '../services/api.js'

const unavailableData = [
  {
    label: 'Sensor readings',
    detail: 'No sensor inventory or readings endpoint is available.',
    icon: Activity,
    to: '/app/sensors',
  },
  {
    label: 'Risk and alerts',
    detail: 'The current backend does not expose risk or alerts endpoints.',
    icon: Bell,
    to: '/app/alerts',
  },
]

function BackendStatusCard({ health, onRetry }) {
  const isConnected = health.status === 'connected'
  const isLoading = health.status === 'loading'
  const label = isLoading
    ? 'Checking connection'
    : isConnected
      ? 'Database connected'
      : 'Connection unavailable'
  const tone = isLoading
    ? 'ui-status-loading'
    : isConnected
      ? 'ui-status-success'
      : 'ui-status-error'

  return (
    <section className="rounded-2xl border border-white/15 bg-white/[0.08] p-4 backdrop-blur-sm sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/10 text-emerald-100">
            <Database size={19} aria-hidden="true" />
          </span>
          <div>
            <p className="text-xs font-semibold text-white/65">Platform status</p>
            <p className="mt-0.5 font-display text-base font-bold text-white">Backend health</p>
          </div>
        </div>
        <span className={`ui-status ml-auto ${tone}`}>
          <span
            className={`size-1.5 rounded-full ${
              isLoading ? 'bg-slate-400' : isConnected ? 'bg-emerald-600' : 'bg-rose-600'
            }`}
            aria-hidden="true"
          />
          <span className="sr-only">Status: </span>
          {label}
        </span>
      </div>

      <div className="mt-4 border-t border-white/10 pt-3">
        {isLoading ? (
          <p role="status" className="text-sm leading-6 text-white/70">
            Checking the existing health endpoint…
          </p>
        ) : isConnected ? (
          <p className="text-sm leading-6 text-white/75">
            The health endpoint confirms the API and database are responding.
          </p>
        ) : (
          <div role="alert">
            <p className="text-sm leading-6 text-white/80">
              {health.error || 'The health endpoint did not confirm database connectivity.'}
            </p>
          </div>
        )}
        <button
          type="button"
          onClick={onRetry}
          disabled={isLoading}
          className="mt-3 inline-flex min-h-9 items-center gap-2 rounded-lg border border-white/20 px-3 text-xs font-bold text-white transition hover:bg-white/10 disabled:cursor-wait disabled:opacity-60"
        >
          <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} aria-hidden="true" />
          {isLoading ? 'Checking' : 'Refresh status'}
        </button>
      </div>
    </section>
  )
}

function FarmOverview({ farms, status, error, onRefresh }) {
  return (
    <section className="ui-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4 sm:px-6">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="font-display text-lg font-bold tracking-tight text-forest-950">
              Farm portfolio
            </h2>
            {status === 'success' && (
              <span className="ui-status ui-status-success">
                {farms.length} {farms.length === 1 ? 'farm' : 'farms'}
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-neutral-600">
            Records returned by the authenticated farms API
          </p>
        </div>
        <Link to="/app/farms" className="ui-button ui-button-secondary min-h-9 px-3 text-xs">
          Manage farms <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </div>

      <div className="p-5 sm:p-6">
        {status === 'loading' ? (
          <div role="status" className="space-y-3">
            <span className="sr-only">Loading farm records</span>
            <div className="h-14 animate-pulse rounded-xl bg-sage-50" />
            <div className="h-14 animate-pulse rounded-xl bg-sage-50" />
          </div>
        ) : status === 'error' ? (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4">
            <p className="text-sm font-bold text-rose-900">Farm records unavailable</p>
            <p className="mt-1 text-xs leading-5 text-rose-800">{error}</p>
            <button
              type="button"
              onClick={onRefresh}
              className="ui-button ui-button-secondary mt-3 min-h-9 px-3 text-xs"
            >
              <RefreshCw size={14} aria-hidden="true" /> Retry farms
            </button>
          </div>
        ) : farms.length === 0 ? (
          <EmptyState
            icon={Map}
            title="No farms have been added"
            description="Add a farm to organize your real field records. No farm health score is inferred."
            compact
          />
        ) : (
          <ul className="divide-y divide-border">
            {farms.slice(0, 5).map((farm) => (
              <li key={farm.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                <span className="flex min-w-0 items-center gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-sage-50 text-forest-800">
                    <Map size={17} aria-hidden="true" />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-bold text-forest-950">{farm.name}</span>
                    <span className="mt-0.5 block text-xs text-neutral-600">Farm record</span>
                  </span>
                </span>
                <span className="ui-status ui-status-neutral">Not assessed</span>
              </li>
            ))}
            {farms.length > 5 && (
              <li className="pt-3 text-xs font-semibold text-neutral-600">
                {farms.length - 5} additional farm records
              </li>
            )}
          </ul>
        )}
      </div>

      <div className="border-t border-border bg-neutral-50 px-5 py-3 sm:px-6">
        <p className="text-xs leading-5 text-neutral-600">
          Farm health is not calculated because crop assessments and sensor readings are unavailable.
        </p>
      </div>
    </section>
  )
}

function DiseaseReadiness({ service, onRetry }) {
  const isLoading = service.status === 'loading'
  const isError = service.status === 'error'
  const modelConfigured = service.data?.model_configured === true
  const title = isLoading
    ? 'Checking disease service'
    : isError
      ? 'Disease service unavailable'
      : modelConfigured
        ? 'Model configured'
        : 'Model not configured'
  const statusClass = isLoading
    ? 'ui-status-loading'
    : isError
      ? 'ui-status-error'
      : modelConfigured
        ? 'ui-status-success'
        : 'ui-status-warning'

  return (
    <div className="flex items-start gap-3 py-3">
      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-sage-50 text-forest-800">
        <ScanSearch size={17} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-bold text-forest-950">Disease-detection service</p>
          <span className={`ui-status ${statusClass}`}>{title}</span>
        </div>
        <p className="mt-1 text-xs leading-5 text-neutral-600">
          {isLoading
            ? 'Reading the existing service-status endpoint.'
            : isError
              ? service.error
              : service.data?.message || 'The endpoint reports model configuration only; it does not provide detection results.'}
        </p>
        {isError && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-2 inline-flex items-center gap-1.5 text-xs font-bold text-forest-800 hover:text-forest-950"
          >
            <RefreshCw size={13} aria-hidden="true" /> Retry status
          </button>
        )}
      </div>
    </div>
  )
}

function DataAvailability({ service, onRetryService }) {
  return (
    <section className="ui-card p-5 sm:p-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-[0.12em] text-forest-700/70">
          Data coverage
        </p>
        <h2 className="mt-1 font-display text-lg font-bold tracking-tight text-forest-950">
          What the API can report
        </h2>
        <p className="mt-1 text-xs leading-5 text-neutral-600">
          Live values appear only when an existing endpoint returns them.
        </p>
      </div>

      <div className="mt-3 divide-y divide-border">
        {unavailableData.map(({ label, detail, icon: Icon, to }) => (
          <div key={label} className="flex items-start gap-3 py-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-neutral-100 text-neutral-600">
              <Icon size={17} aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-bold text-forest-950">{label}</p>
                <span className="ui-status ui-status-warning">Unavailable</span>
              </div>
              <p className="mt-1 text-xs leading-5 text-neutral-600">{detail}</p>
            </div>
            <Link
              to={to}
              aria-label={`Open ${label}`}
              className="mt-1 rounded-md p-1 text-neutral-600 transition hover:bg-sage-50 hover:text-forest-900 focus-visible:outline"
            >
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
        ))}
        <DiseaseReadiness service={service} onRetry={onRetryService} />
      </div>
    </section>
  )
}

export default function DashboardPage() {
  const {
    health,
    onRetryHealth,
    farms,
    farmsStatus,
    farmsError,
    onRefreshFarms,
  } = useOutletContext()
  const [diseaseService, setDiseaseService] = useState({
    status: 'loading',
    data: null,
    error: '',
  })

  const checkDiseaseService = useCallback(async () => {
    setDiseaseService({ status: 'loading', data: null, error: '' })
    try {
      const data = await fetchDiseaseDetectionStatus()
      setDiseaseService({ status: 'success', data, error: '' })
    } catch (error) {
      setDiseaseService({
        status: 'error',
        data: null,
        error: getApiErrorMessage(error),
      })
    }
  }, [])

  useEffect(() => {
    checkDiseaseService()
  }, [checkDiseaseService])

  const farmMetric = {
    label: 'Registered farms',
    detail:
      farmsStatus === 'error'
        ? farmsError
        : farmsStatus === 'success'
          ? 'Live records returned by the farms API.'
          : 'Loading farm records from the backend.',
    icon: Map,
    to: '/app/farms',
    value: farmsStatus === 'success' ? farms.length.toLocaleString() : '—',
    status: farmsStatus === 'success' ? 'Live data' : farmsStatus === 'loading' ? 'Loading' : 'Unavailable',
    statusTone: farmsStatus === 'success' ? 'success' : farmsStatus === 'loading' ? 'loading' : 'error',
  }
  const diseaseMetric = {
    label: 'Disease model',
    detail:
      diseaseService.status === 'error'
        ? diseaseService.error
        : diseaseService.status === 'loading'
          ? 'Checking the existing disease-service status endpoint.'
          : diseaseService.data?.message || 'Model status returned by the backend.',
    icon: ScanSearch,
    to: '/app/disease-detection',
    value:
      diseaseService.status !== 'success'
        ? '—'
        : diseaseService.data?.model_configured
          ? 'Configured'
          : 'Not configured',
    status:
      diseaseService.status === 'error'
        ? 'API unavailable'
        : diseaseService.status === 'loading'
          ? 'Checking'
          : diseaseService.data?.model_configured
            ? 'Model ready'
            : 'Unavailable',
    statusTone:
      diseaseService.status === 'error'
        ? 'error'
        : diseaseService.status === 'loading'
          ? 'loading'
          : diseaseService.data?.model_configured
            ? 'success'
            : 'warning',
  }
  const metrics = [
    farmMetric,
    {
      label: 'Crop records',
      detail: 'Crop records are available for an authenticated farm and zone.',
      icon: Sprout,
      to: '/app/crops',
      value: 'Available',
      status: 'Farm-scoped API',
      statusTone: 'success',
    },
    {
      label: 'Sensor devices',
      detail: 'No sensor inventory or readings endpoint is available.',
      icon: Activity,
      to: '/app/sensors',
      value: '—',
      status: 'API unavailable',
      statusTone: 'warning',
    },
    diseaseMetric,
  ]

  return (
    <div className="space-y-6 sm:space-y-7">
      <section className="relative isolate overflow-hidden rounded-3xl bg-gradient-to-br from-forest-950 via-forest-900 to-[#17613e] px-5 py-6 text-white shadow-[0_24px_60px_-38px_rgba(16,45,33,0.8)] sm:px-8 sm:py-8 xl:px-9">
        <div aria-hidden="true" className="absolute -right-10 -top-20 -z-10 size-72 rounded-full border border-white/10" />
        <div aria-hidden="true" className="absolute -right-2 -top-12 -z-10 size-56 rounded-full border border-white/[0.07]" />
        <div className="relative grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.6fr)] xl:items-center">
          <div className="min-w-0 max-w-3xl">
            <p className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.08] px-3 py-1.5 text-[0.65rem] font-extrabold uppercase tracking-[0.16em] text-emerald-100">
              <span className="size-1.5 rounded-full bg-emerald-300" aria-hidden="true" />
              Field operations
            </p>
            <h2 className="mt-4 font-display text-3xl font-bold leading-tight tracking-[-0.04em] sm:text-4xl">
              A clearer view of your farm operations.
            </h2>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-white/70 sm:text-base">
              Review live farm records and service readiness. Measurements and assessments appear only when the connected APIs provide them.
            </p>
            <div className="mt-5 flex flex-wrap gap-2.5">
              <Link
                to="/app/farms"
                className="ui-button bg-white text-forest-950 hover:bg-sage-50"
              >
                Manage farms <ArrowRight size={16} aria-hidden="true" />
              </Link>
              <Link
                to="/app/disease-detection"
                className="ui-button border border-white/20 bg-white/[0.08] text-white hover:bg-white/[0.14]"
              >
                Disease service <ScanSearch size={16} aria-hidden="true" />
              </Link>
            </div>
          </div>
          <BackendStatusCard health={health} onRetry={onRetryHealth} />
        </div>
      </section>

      <section aria-label="Live farm and service summary" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map((metric) => (
          <Link
            key={metric.label}
            to={metric.to}
            className="block h-full rounded-card focus-visible:outline"
            aria-label={`${metric.label}: ${metric.value}. ${metric.detail}`}
          >
            <MetricCard {...metric} />
          </Link>
        ))}
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
        <FarmOverview
          farms={farms}
          status={farmsStatus}
          error={farmsError}
          onRefresh={onRefreshFarms}
        />
        <DataAvailability
          service={diseaseService}
          onRetryService={checkDiseaseService}
        />
      </div>

      <section className="flex flex-col gap-3 rounded-2xl border border-dashed border-forest-900/15 bg-white/70 px-4 py-4 sm:flex-row sm:items-start sm:gap-4 sm:px-5">
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-sage-50 text-forest-800">
          <Activity size={19} aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-sm font-bold text-forest-950">Environmental trends are not available yet</h2>
          <p className="mt-1 text-xs leading-5 text-neutral-600">
            The current API does not provide sensor history, so this overview shows no chart, reading, risk score, or inferred farm-health result.
          </p>
        </div>
        <Link
          to="/app/sensors"
          className="inline-flex min-h-9 shrink-0 items-center gap-2 text-xs font-bold text-forest-800 hover:text-forest-950 sm:ml-auto"
        >
          Sensor monitoring <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </section>
    </div>
  )
}
