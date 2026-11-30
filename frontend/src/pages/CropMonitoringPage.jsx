import { useEffect, useState } from 'react'
import { CalendarDays, Leaf, Plus, RefreshCw, Sprout, X } from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import EmptyState from '../components/app/EmptyState.jsx'
import {
  createFarmCrop,
  fetchFarmCrops,
  fetchFarmZones,
  getApiErrorMessage,
} from '../services/api.js'

function formatDate(value) {
  if (!value) return 'Not recorded'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(
    new Date(`${value}T00:00:00`),
  )
}

export default function CropMonitoringPage() {
  const {
    farms,
    farmsStatus,
    farmsError,
    selectedFarmId,
    onRefreshFarms,
  } = useOutletContext()
  const [crops, setCrops] = useState([])
  const [cropsStatus, setCropsStatus] = useState('idle')
  const [cropsError, setCropsError] = useState('')
  const [zones, setZones] = useState([])
  const [zonesStatus, setZonesStatus] = useState('idle')
  const [zonesError, setZonesError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [formOpen, setFormOpen] = useState(false)
  const [name, setName] = useState('')
  const [zoneId, setZoneId] = useState('')
  const [variety, setVariety] = useState('')
  const [growthStage, setGrowthStage] = useState('')
  const [plantedOn, setPlantedOn] = useState('')
  const [expectedHarvestOn, setExpectedHarvestOn] = useState('')
  const [formError, setFormError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [saving, setSaving] = useState(false)
  const selectedFarm = farms.find((farm) => farm.id === selectedFarmId)

  useEffect(() => {
    if (farmsStatus !== 'success' || !selectedFarmId) {
      setCrops([])
      setZones([])
      setCropsStatus('idle')
      setZonesStatus('idle')
      return undefined
    }

    let active = true
    setCropsStatus('loading')
    setCropsError('')
    setZonesStatus('loading')
    setZonesError('')

    fetchFarmCrops(selectedFarmId)
      .then((data) => {
        if (!active) return
        setCrops(data)
        setCropsStatus('success')
      })
      .catch((error) => {
        if (!active) return
        setCropsError(getApiErrorMessage(error))
        setCropsStatus('error')
      })

    fetchFarmZones(selectedFarmId)
      .then((data) => {
        if (!active) return
        setZones(data)
        setZoneId((current) =>
          data.some((zone) => zone.id === current) ? current : data[0]?.id ?? '',
        )
        setZonesStatus('success')
      })
      .catch((error) => {
        if (!active) return
        setZonesError(getApiErrorMessage(error))
        setZonesStatus('error')
      })

    return () => {
      active = false
    }
  }, [farmsStatus, refreshKey, selectedFarmId])

  useEffect(() => {
    setFormOpen(false)
    setFormError('')
    setSuccessMessage('')
    setName('')
    setVariety('')
    setGrowthStage('')
    setPlantedOn('')
    setExpectedHarvestOn('')
    setZoneId('')
  }, [selectedFarmId])

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')
    setSuccessMessage('')
    setSaving(true)

    try {
      const crop = await createFarmCrop(selectedFarmId, {
        zone_id: zoneId,
        name: name.trim(),
        variety: variety.trim() || null,
        growth_stage: growthStage.trim() || null,
        planted_on: plantedOn || null,
        expected_harvest_on: expectedHarvestOn || null,
      })
      setCrops((current) => [crop, ...current.filter((item) => item.id !== crop.id)])
      setCropsStatus('success')
      setSuccessMessage('Crop record created successfully.')
      setFormOpen(false)
      setName('')
      setVariety('')
      setGrowthStage('')
      setPlantedOn('')
      setExpectedHarvestOn('')
      setRefreshKey((current) => current + 1)
    } catch (error) {
      setFormError(getApiErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  if (farmsStatus === 'loading') {
    return (
      <div role="status" className="rounded-2xl border border-border bg-white p-8 text-center text-sm font-semibold text-forest-700/70">
        Loading farms…
      </div>
    )
  }

  if (farmsStatus === 'error') {
    return (
      <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-5">
        <p className="text-sm font-bold text-rose-900">Farm records unavailable</p>
        <p className="mt-1 text-sm text-rose-800">{farmsError}</p>
        <button
          type="button"
          onClick={onRefreshFarms}
          className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-rose-900 hover:underline"
        >
          <RefreshCw size={15} aria-hidden="true" />
          Retry farms
        </button>
      </div>
    )
  }

  if (farms.length === 0) {
    return (
      <section className="rounded-2xl border border-border bg-white">
        <EmptyState
          icon={Sprout}
          title="Create a farm before adding crops"
          description="Crop records belong to a zone within one of your farms."
        />
        <div className="flex justify-center pb-8">
          <Link to="/app/farms" className="ui-button bg-forest-900 text-white hover:bg-forest-800">
            Go to farms
          </Link>
        </div>
      </section>
    )
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[0.65rem] font-extrabold uppercase tracking-[0.17em] text-emerald-800">
            Farm management
          </p>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.04em] text-forest-950 sm:text-3xl">
            Crop monitoring
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-forest-700/65">
            View and manage crop records attached to real farm zones.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setRefreshKey((current) => current + 1)}
            disabled={cropsStatus === 'loading' || zonesStatus === 'loading'}
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-border bg-white px-4 text-sm font-bold text-forest-900 transition hover:bg-sage-50 disabled:cursor-wait disabled:opacity-60"
          >
            <RefreshCw size={15} aria-hidden="true" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => {
              setFormError('')
              setFormOpen((open) => !open)
            }}
            disabled={zonesStatus !== 'success' || zones.length === 0}
            title={zonesStatus === 'success' && zones.length === 0 ? 'Add a farm zone first' : undefined}
            className="inline-flex h-10 items-center gap-2 rounded-xl bg-forest-900 px-4 text-sm font-bold text-white transition hover:bg-forest-800 disabled:cursor-not-allowed disabled:opacity-55"
          >
            {formOpen ? <X size={15} aria-hidden="true" /> : <Plus size={15} aria-hidden="true" />}
            {formOpen ? 'Cancel' : 'Add crop'}
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-border bg-white px-5 py-4 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.12em] text-forest-700/60">
          Selected farm
        </p>
        <p className="mt-1 text-base font-bold text-forest-950">
          {selectedFarm?.name || 'Farm selection unavailable'}
        </p>
      </section>

      {formOpen && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-4 rounded-2xl border border-forest-900/10 bg-white p-5 shadow-sm sm:grid-cols-2"
        >
          <label className="text-sm font-semibold text-forest-900">
            Crop name
            <input
              name="cropName"
              required
              maxLength={120}
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="text-sm font-semibold text-forest-900">
            Farm zone
            <select
              name="zoneId"
              required
              value={zoneId}
              onChange={(event) => setZoneId(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 bg-white px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            >
              <option value="">Select a zone</option>
              {zones.map((zone) => (
                <option key={zone.id} value={zone.id}>{zone.name}</option>
              ))}
            </select>
          </label>
          <label className="text-sm font-semibold text-forest-900">
            Variety <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="variety"
              maxLength={120}
              value={variety}
              onChange={(event) => setVariety(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="text-sm font-semibold text-forest-900">
            Growth stage <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="growthStage"
              maxLength={80}
              value={growthStage}
              onChange={(event) => setGrowthStage(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="text-sm font-semibold text-forest-900">
            Planted on <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="plantedOn"
              type="date"
              value={plantedOn}
              onChange={(event) => setPlantedOn(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          <label className="text-sm font-semibold text-forest-900">
            Expected harvest <span className="font-normal text-forest-700/50">(optional)</span>
            <input
              name="expectedHarvestOn"
              type="date"
              min={plantedOn || undefined}
              value={expectedHarvestOn}
              onChange={(event) => setExpectedHarvestOn(event.target.value)}
              className="mt-2 h-11 w-full rounded-xl border border-forest-900/15 px-3 text-sm font-normal outline-none focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
            />
          </label>
          {formError && (
            <p role="alert" className="text-sm text-rose-700 sm:col-span-2">
              {formError}
            </p>
          )}
          <button
            type="submit"
            disabled={saving || !name.trim() || !zoneId}
            className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-5 text-sm font-bold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-55 sm:col-span-2 sm:justify-self-start"
          >
            {saving ? 'Saving…' : 'Save crop'}
          </button>
        </form>
      )}

      {successMessage && (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-800">
          {successMessage}
        </p>
      )}

      {zonesStatus === 'loading' && (
        <p role="status" className="text-sm text-forest-700/65">Loading farm zones…</p>
      )}
      {zonesStatus === 'error' && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          Could not load farm zones: {zonesError}
        </div>
      )}
      {zonesStatus === 'success' && zones.length === 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-bold text-amber-950">Add a zone before recording crops</p>
          <p className="mt-1 text-sm text-amber-900/80">
            Crops must belong to a zone in the selected farm.
          </p>
          <Link to="/app/farms" className="mt-3 inline-flex text-sm font-bold text-forest-900 hover:underline">
            Manage farm zones
          </Link>
        </div>
      )}
      {cropsStatus === 'loading' && (
        <div role="status" className="rounded-2xl border border-border bg-white p-8 text-center text-sm font-semibold text-forest-700/70">
          Loading crop records…
        </div>
      )}
      {cropsStatus === 'error' && (
        <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-5">
          <p className="text-sm font-bold text-rose-900">Could not load crop records</p>
          <p className="mt-1 text-sm text-rose-800">{cropsError}</p>
          <button
            type="button"
            onClick={() => setRefreshKey((current) => current + 1)}
            className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-rose-900 hover:underline"
          >
            <RefreshCw size={15} aria-hidden="true" />
            Retry crops
          </button>
        </div>
      )}
      {cropsStatus === 'success' && crops.length === 0 && (
        <section className="rounded-2xl border border-forest-900/[0.07] bg-white shadow-sm">
          <EmptyState
            icon={Sprout}
            title="No crop records for this farm"
            description={
              zones.length
                ? 'Add a crop to a zone to begin tracking real crop records.'
                : 'Add a farm zone before recording crops.'
            }
          />
        </section>
      )}
      {cropsStatus === 'success' && crops.length > 0 && (
        <section aria-label="Crop records" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {crops.map((crop) => {
            const zone = zones.find((item) => item.id === crop.zone_id)
            return (
              <article
                key={crop.id}
                className="rounded-2xl border border-forest-900/[0.07] bg-white p-5 shadow-[0_8px_24px_-22px_rgba(16,54,38,0.3)]"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="grid size-11 place-items-center rounded-xl bg-sage-50 text-forest-800">
                    <Leaf size={20} aria-hidden="true" />
                  </span>
                  <span className="rounded-full bg-sage-50 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-forest-800">
                    {zone?.name || 'Zone unavailable'}
                  </span>
                </div>
                <h3 className="mt-5 break-words text-lg font-bold text-forest-950">{crop.name}</h3>
                <p className="mt-1 text-sm text-forest-700/70">
                  {crop.variety || 'Variety not provided'}
                </p>
                <p className="mt-3 text-xs text-forest-700/65">
                  {crop.growth_stage || 'Growth stage not recorded'}
                </p>
                <div className="mt-5 space-y-2 border-t border-forest-900/[0.07] pt-4 text-xs text-forest-700/60">
                  <p className="flex items-center gap-2">
                    <CalendarDays size={14} aria-hidden="true" />
                    Planted: {formatDate(crop.planted_on)}
                  </p>
                  <p className="flex items-center gap-2">
                    <CalendarDays size={14} aria-hidden="true" />
                    Expected harvest: {formatDate(crop.expected_harvest_on)}
                  </p>
                </div>
              </article>
            )
          })}
        </section>
      )}
    </div>
  )
}
