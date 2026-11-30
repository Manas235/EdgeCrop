import { useCallback, useEffect, useState } from 'react'
import {
  ArrowUp,
  Check,
  CircleAlert,
  CircleCheck,
  ImagePlus,
  LoaderCircle,
  LockKeyhole,
  ScanLine,
  RefreshCw,
  ScanSearch,
  Trash2,
} from 'lucide-react'
import {
  fetchDiseaseDetectionStatus,
  getApiErrorMessage,
} from '../services/api.js'

export default function DiseaseDetectionPage() {
  const [service, setService] = useState({
    status: 'loading',
    data: null,
    error: '',
  })
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [fileError, setFileError] = useState('')

  const checkService = useCallback(async () => {
    setService({ status: 'loading', data: null, error: '' })
    try {
      const data = await fetchDiseaseDetectionStatus()
      setService({ status: 'available', data, error: '' })
    } catch (error) {
      setService({
        status: 'error',
        data: null,
        error: getApiErrorMessage(error),
      })
    }
  }, [])

  useEffect(() => {
    checkService()
  }, [checkService])

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl('')
      return undefined
    }

    const url = URL.createObjectURL(selectedFile)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [selectedFile])

  function handleFileChange(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    setFileError('')
    if (!file) return

    const supportedTypes = ['image/jpeg', 'image/png', 'image/webp']
    if (!supportedTypes.includes(file.type)) {
      setSelectedFile(null)
      setFileError('Choose a JPEG, PNG, or WebP image.')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setSelectedFile(null)
      setFileError('Image must be 10 MiB or smaller.')
      return
    }
    setSelectedFile(file)
  }

  function clearSelectedFile() {
    setSelectedFile(null)
    setFileError('')
  }

  const modelConfigured = service.data?.model_configured === true
  const serviceMessage =
    service.status === 'loading'
      ? 'Checking disease-detection API'
      : service.status === 'error'
        ? 'Disease-detection API unavailable'
        : modelConfigured
          ? 'Model configured'
          : 'Model not configured'
  return (
    <div className="space-y-6">
      <section className="relative isolate overflow-hidden rounded-3xl bg-gradient-to-br from-forest-950 via-forest-900 to-[#17613e] px-5 py-7 text-white shadow-[0_24px_60px_-38px_rgba(16,45,33,0.8)] sm:px-8 sm:py-9">
        <div aria-hidden="true" className="absolute -right-8 -top-16 -z-10 size-64 rounded-full border border-white/10" />
        <div>
          <p className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.08] px-3 py-1.5 text-[0.65rem] font-extrabold uppercase tracking-[0.16em] text-emerald-100">
            <ScanLine size={14} aria-hidden="true" /> Crop intelligence
          </p>
          <h2 className="mt-4 font-display text-3xl font-bold tracking-[-0.04em] sm:text-4xl">
            AI disease detection
          </h2>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-white/70">
            Preview a crop image and check service readiness. Predictions remain disabled until a real inference model is configured.
          </p>
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
        <section className="rounded-2xl border border-forest-900/[0.07] bg-white p-5 shadow-[0_14px_36px_-30px_rgba(16,54,38,0.55)] sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="font-display text-lg font-bold text-forest-950">Crop image</h3>
              <p className="mt-1 text-xs leading-5 text-forest-700/60">JPEG, PNG, or WebP · up to 10 MiB</p>
            </div>
            {selectedFile && (
              <button
                type="button"
                onClick={clearSelectedFile}
                className="inline-flex size-9 items-center justify-center rounded-xl text-forest-700 transition hover:bg-rose-50 hover:text-rose-700"
                aria-label="Remove selected image"
                title="Remove image"
              >
                <Trash2 size={17} aria-hidden="true" />
              </button>
            )}
          </div>

          {previewUrl ? (
            <div className="mt-5 overflow-hidden rounded-2xl border border-forest-900/[0.08] bg-[#f7f9f6]">
              <img src={previewUrl} alt="Local preview of selected crop" className="max-h-[28rem] w-full object-contain" />
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-forest-900/[0.07] bg-white px-4 py-3">
                <span className="flex min-w-0 items-center gap-2 text-sm font-semibold text-forest-900">
                  <Check size={15} className="shrink-0 text-emerald-700" aria-hidden="true" />
                  <span className="truncate">{selectedFile.name}</span>
                </span>
                <span className="text-xs text-forest-700/55">{(selectedFile.size / (1024 * 1024)).toFixed(2)} MiB · local preview only</span>
              </div>
            </div>
          ) : (
            <label htmlFor="crop-image" className="mt-5 flex min-h-64 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-emerald-900/20 bg-gradient-to-b from-emerald-50/70 to-white px-5 py-8 text-center transition hover:border-emerald-700/45 hover:bg-emerald-50/60">
              <span className="grid size-14 place-items-center rounded-2xl bg-white text-emerald-800 shadow-sm ring-1 ring-emerald-900/10">
                <ImagePlus size={25} aria-hidden="true" />
              </span>
              <span className="mt-4 text-sm font-bold text-forest-950">Select a crop image</span>
              <span className="mt-1 max-w-sm text-xs leading-5 text-forest-700/60">Choose a clear leaf or canopy photo. The preview stays in this browser.</span>
              <span className="mt-4 inline-flex items-center gap-2 rounded-xl bg-forest-900 px-4 py-2.5 text-xs font-bold text-white">
                Browse files <ArrowUp size={14} aria-hidden="true" />
              </span>
              <input
                id="crop-image"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>
          )}
          {fileError && <p role="alert" className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{fileError}</p>}
          {previewUrl && (
            <label htmlFor="replace-crop-image" className="mt-3 inline-flex cursor-pointer items-center gap-2 text-xs font-bold text-emerald-800 hover:text-emerald-950">
              Choose a different image <input id="replace-crop-image" type="file" accept="image/jpeg,image/png,image/webp" onChange={handleFileChange} className="sr-only" />
            </label>
          )}
        </section>

        <section className="overflow-hidden rounded-2xl border border-forest-900/[0.07] bg-white shadow-[0_14px_36px_-30px_rgba(16,54,38,0.55)]">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forest-900/[0.07] px-5 py-4 sm:px-6">
            <div>
              <h3 className="font-display font-bold text-forest-950">Analysis readiness</h3>
              <p className="mt-1 text-xs text-forest-700/55">Connected service status</p>
            </div>
            <div className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-[0.68rem] font-bold ${
              service.status === 'error'
                ? 'border-rose-200 bg-rose-50 text-rose-700'
                : service.status === 'loading'
                  ? 'border-slate-200 bg-slate-50 text-slate-600'
                  : modelConfigured
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                    : 'border-amber-200 bg-amber-50 text-amber-800'
            }`}>
              {service.status === 'loading' ? <LoaderCircle size={14} className="animate-spin" aria-hidden="true" /> : service.status === 'error' ? <CircleAlert size={14} aria-hidden="true" /> : modelConfigured ? <CircleCheck size={14} aria-hidden="true" /> : <CircleAlert size={14} aria-hidden="true" />}
              {serviceMessage}
            </div>
          </div>

          <div className="space-y-5 p-5 sm:p-6">
            {service.status === 'error' ? (
              <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4">
                <p className="text-sm font-bold text-rose-900">Could not check analysis availability</p>
                <p className="mt-1 text-xs leading-5 text-rose-800">{service.error}</p>
                <button type="button" onClick={checkService} className="mt-3 inline-flex items-center gap-2 text-xs font-bold text-rose-900 hover:underline">
                  <RefreshCw size={13} aria-hidden="true" /> Retry status check
                </button>
              </div>
            ) : service.status === 'loading' ? (
              <div role="status" className="space-y-3">
                <span className="sr-only">Checking disease detection service</span>
                <div className="h-4 w-2/3 animate-pulse rounded bg-forest-50" />
                <div className="h-20 animate-pulse rounded-xl bg-forest-50" />
              </div>
            ) : (
              <div className={`rounded-xl border p-4 ${
                modelConfigured ? 'border-emerald-200 bg-emerald-50/70' : 'border-amber-200 bg-amber-50/70'
              }`}>
                <div className="flex items-start gap-3">
                  <LockKeyhole size={18} className={modelConfigured ? 'mt-0.5 text-emerald-800' : 'mt-0.5 text-amber-800'} aria-hidden="true" />
                  <div>
                    <p className="text-sm font-bold text-forest-950">{modelConfigured ? 'Inference endpoint unavailable' : 'Model not configured'}</p>
                    <p className="mt-1 text-xs leading-5 text-forest-700/70">
                      {service.data?.message ?? 'No prediction can be produced until an inference model is connected.'}
                    </p>
                  </div>
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              {[
                ['Predicted disease', 'No result'],
                ['Confidence', '—'],
                ['Crop identified', 'No result'],
                ['Recommendations', 'Unavailable'],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl border border-forest-900/[0.06] bg-[#fbfcfa] p-3">
                  <p className="text-[0.68rem] font-semibold text-forest-700/60">{label}</p>
                  <p className="mt-1 text-sm font-bold text-forest-900">{value}</p>
                </div>
              ))}
            </div>

            <button
              type="button"
              disabled
              title="Analysis is disabled because the backend has no configured inference model."
              className="inline-flex h-11 w-full cursor-not-allowed items-center justify-center gap-2 rounded-xl bg-forest-900 px-4 text-sm font-bold text-white/55"
            >
              <ScanSearch size={17} aria-hidden="true" />
              Analysis unavailable
            </button>
            <p className="text-center text-[0.68rem] leading-5 text-forest-700/55">
              The preview stays on this device; no image is sent to the API and no prediction is generated.
            </p>
          </div>
        </section>
      </div>
    </div>
  )
}
