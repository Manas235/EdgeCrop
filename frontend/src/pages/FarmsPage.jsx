import { useCallback, useEffect, useState } from 'react'
import { Map, MapPin, Plus, RefreshCw, X } from 'lucide-react'
import { useOutletContext } from 'react-router-dom'
import EmptyState from '../components/app/EmptyState.jsx'
import {
  createFarm,
  createFarmZone,
  fetchFarmZones,
  getApiErrorMessage,
} from '../services/api.js'

function formatCreatedDate(value) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

function FarmZones({ farm }) {
  const [zones, setZones] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [name, setName] = useState('')
  const [area, setArea] = useState('')
  const [formError, setFormError] = useState('')
  const [message, setMessage] = useState('')
  const [saving, setSaving] = useState(false)

  const refreshZones = useCallback(async () => {
    setStatus('loading')
    setError('')
    try {
      const data = await fetchFarmZones(farm.id)
      setZones(data)
      setStatus('success')
      return true
    } catch (requestError) {
      setError(getApiErrorMessage(requestError))
      setStatus('error')
      return false
    }
  }, [farm.id])

  useEffect(() => {
    refreshZones()
  }, [refreshZones])

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')
    setMessage('')
    setSaving(true)

    try {
      await createFarmZone(farm.id, {
        name: name.trim(),
        area_hectares: area || null,
      })
      setName('')
      setArea('')
      setFormOpen(false)
      const refreshed = await refreshZones()
      setMessage(
        refreshed
          ? 'Zone created successfully.'
          : 'Zone created, but the zone list could not be refreshed.',
      )
    } catch (requestError) {
      setFormError(getApiErrorMessage(requestError))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="mt-5 border-t border-forest-900/[0.07] pt-4">
      <div className="flex items-center justify-between gap-3">
        <h4 className="text-sm font-bold text-forest-950">Farm zones</h4>
        <button
          type="button"
          onClick={() => {
            setFormError('')
            setFormOpen((open) => !open)
          }}
          className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-forest-900/10 px-3 text-xs font-bold text-forest-900 transition hover:bg-sage-50"
        >
          {formOpen ? <X size={14} aria-hidden="true" /> : <Plus size={14} aria-hidden="true" />}
          {formOpen ? 'Cancel' : 'Add zone'}
        </button>
      </div>

      {formOpen && (
        <form onSubmit={handleSubmit} className="mt-4 grid gap-3 sm:grid-cols-2">
          <label className="text-xs font-semibold text-forest-900">
            Zone name
            <input
              name="zoneName"
              required
              maxLength={120}
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="mt-1.5 h-10 w-full rounded-lg border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="text-xs font-semibold text-forest-900">
            Area in hectares <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="areaHectares"
              type="number"
              min="0.0001"
              max="99999999.9999"
              step="0.0001"
              value={area}
              onChange={(event) => setArea(event.target.value)}
              className="mt-1.5 h-10 w-full rounded-lg border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <button
            type="submit"
            disabled={saving || !name.trim()}
            className="inline-flex min-h-10 items-center justify-center rounded-lg bg-forest-900 px-4 text-xs font-bold text-white transition hover:bg-forest-800 disabled:cursor-not-allowed disabled:opacity-55 sm:col-span-2 sm:justify-self-start"
          >
            {saving ? 'Saving…' : 'Save zone'}
          </button>
          {formError && (
            <p role="alert" className="text-xs text-rose-700 sm:col-span-2">
              {formError}
            </p>
          )}
        </form>
      )}

      {message && (
        <p role="status" className="mt-3 text-xs font-semibold text-emerald-800">
          {message}
        </p>
      )}

      {status === 'loading' && (
        <p role="status" className="mt-3 text-xs text-forest-700/65">Loading zones…</p>
      )}
      {status === 'error' && (
        <div role="alert" className="mt-3 rounded-lg bg-rose-50 p-3">
          <p className="text-xs text-rose-800">{error}</p>
          <button
            type="button"
            onClick={refreshZones}
            className="mt-2 inline-flex items-center gap-1.5 text-xs font-bold text-rose-900 hover:underline"
          >
            <RefreshCw size={13} aria-hidden="true" />
            Retry zones
          </button>
        </div>
      )}
      {status === 'success' && zones.length === 0 && (
        <p className="mt-3 text-xs leading-5 text-forest-700/60">
          No zones have been added to this farm.
        </p>
      )}
      {status === 'success' && zones.length > 0 && (
        <ul className="mt-3 space-y-2">
          {zones.map((zone) => (
            <li
              key={zone.id}
              className="flex items-center justify-between gap-3 rounded-lg bg-sage-50/70 px-3 py-2"
            >
              <span className="min-w-0 truncate text-xs font-semibold text-forest-900">
                {zone.name}
              </span>
              <span className="shrink-0 text-[0.68rem] text-forest-700/60">
                {zone.area_hectares == null ? 'Area not provided' : `${zone.area_hectares} ha`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default function FarmsPage() {
  const { farms, farmsStatus, farmsError, onRefreshFarms } = useOutletContext()
  const [formOpen, setFormOpen] = useState(false)
  const [name, setName] = useState('')
  const [location, setLocation] = useState('')
  const [formError, setFormError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')
    setSuccessMessage('')
    setSaving(true)

    try {
      await createFarm({ name, location: location || null })
      setName('')
      setLocation('')
      setFormOpen(false)
      const refreshed = await onRefreshFarms()
      setSuccessMessage(
        refreshed
          ? 'Farm created successfully.'
          : 'Farm created, but the farm list could not be refreshed.',
      )
    } catch (error) {
      setFormError(getApiErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[0.65rem] font-extrabold uppercase tracking-[0.17em] text-emerald-800">
            EdgeCrop workspace
          </p>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.04em] text-forest-950 sm:text-3xl">
            Farms
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-forest-700/65">
            Manage the farms in your account. Your farm records are private to you.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setFormError('')
            setFormOpen((open) => !open)
          }}
          className="inline-flex h-10 w-fit items-center gap-2 rounded-xl bg-forest-900 px-4 text-sm font-bold text-white transition hover:bg-forest-800"
        >
          {formOpen ? <X size={16} aria-hidden="true" /> : <Plus size={16} aria-hidden="true" />}
          {formOpen ? 'Cancel' : 'Add farm'}
        </button>
      </section>

      {formOpen && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-4 rounded-2xl border border-forest-900/10 bg-white p-5 shadow-sm sm:grid-cols-[1fr_1fr_auto] sm:items-end"
        >
          <label className="block text-sm font-semibold text-forest-900">
            Farm name
            <input
              name="name"
              required
              maxLength={120}
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. North Field"
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="block text-sm font-semibold text-forest-900">
            Location <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="location"
              maxLength={255}
              value={location}
              onChange={(event) => setLocation(event.target.value)}
              placeholder="Town, region"
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <button
            type="submit"
            disabled={saving || !name.trim()}
            className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-5 text-sm font-bold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-55"
          >
            {saving ? 'Saving…' : 'Save farm'}
          </button>
          {formError && (
            <p role="alert" className="text-sm text-rose-700 sm:col-span-3">
              {formError}
            </p>
          )}
        </form>
      )}

      {successMessage && (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-800">
          {successMessage}
        </p>
      )}

      {farmsStatus === 'loading' && (
        <div role="status" className="rounded-2xl border border-forest-900/[0.07] bg-white p-8 text-center text-sm font-semibold text-forest-700/70">
          Loading your farms…
        </div>
      )}

      {farmsStatus === 'error' && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5" role="alert">
          <p className="text-sm font-bold text-rose-900">Could not load your farms</p>
          <p className="mt-1 text-sm text-rose-800">{farmsError}</p>
          <button
            type="button"
            onClick={onRefreshFarms}
            className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-rose-900 hover:underline"
          >
            <RefreshCw size={15} aria-hidden="true" />
            Try again
          </button>
        </div>
      )}

      {farmsStatus === 'success' && farms.length === 0 && (
        <section className="rounded-2xl border border-forest-900/[0.07] bg-white shadow-sm">
          <EmptyState
            icon={Map}
            title="No farms yet"
            description="Add a farm to start organizing its zones and crops. Farms you create are saved to your account."
          />
        </section>
      )}

      {farmsStatus === 'success' && farms.length > 0 && (
        <section aria-label="Your farms" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {farms.map((farm) => (
            <article
              key={farm.id}
              className="rounded-2xl border border-forest-900/[0.07] bg-white p-5 shadow-[0_8px_24px_-22px_rgba(16,54,38,0.3)]"
            >
              <div className="flex items-start justify-between gap-4">
                <span className="grid size-11 place-items-center rounded-xl bg-emerald-50 text-emerald-800">
                  <Map size={20} aria-hidden="true" />
                </span>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-emerald-800">
                  Your farm
                </span>
              </div>
              <h3 className="mt-5 break-words text-lg font-bold text-forest-950">{farm.name}</h3>
              <p className="mt-2 flex items-center gap-2 text-sm text-forest-700/65">
                <MapPin size={15} aria-hidden="true" />
                {farm.location || 'Location not provided'}
              </p>
              <p className="mt-5 border-t border-forest-900/[0.07] pt-4 text-xs text-forest-700/50">
                Added {formatCreatedDate(farm.created_at)}
              </p>
              <FarmZones farm={farm} />
            </article>
          ))}
        </section>
      )}
    </div>
  )
}
