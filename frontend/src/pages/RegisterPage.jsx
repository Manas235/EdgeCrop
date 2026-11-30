import { useState } from 'react'
import { ArrowRight, Leaf, LoaderCircle } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../components/auth/AuthProvider.jsx'
import { getApiErrorMessage } from '../services/api.js'

export default function RegisterPage() {
  const navigate = useNavigate()
  const { signUp } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const user = await signUp({ email, password })
      if (!user) return
      navigate('/app', { replace: true })
    } catch (requestError) {
      setError(getApiErrorMessage(requestError))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="grid min-h-screen bg-cream lg:grid-cols-[1fr_0.9fr]">
      <section className="flex items-center justify-center px-5 py-12 sm:px-8">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-10 inline-flex items-center gap-3 text-forest-950">
            <span className="grid size-11 place-items-center rounded-2xl bg-forest-900 text-white">
              <Leaf size={22} aria-hidden="true" />
            </span>
            <span className="text-xl font-extrabold tracking-[-0.06em]">
              edge<span className="text-emerald-700">crop</span>
            </span>
          </Link>

          <p className="text-xs font-extrabold uppercase tracking-[0.17em] text-emerald-800">
            Your growing workspace
          </p>
          <h1 className="mt-3 text-3xl font-bold tracking-[-0.04em] text-forest-950">
            Create your account
          </h1>
          <p className="mt-2 text-sm leading-6 text-forest-700/70">
            Set up an account to manage your farms.
          </p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            <label className="block text-sm font-semibold text-forest-900">
              Email address
              <input
                type="email"
                name="email"
                autoComplete="email"
                required
                maxLength={320}
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value)
                  setError('')
                }}
                className="mt-2 h-12 w-full rounded-xl border border-forest-900/15 bg-white px-4 font-normal outline-none transition focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
              />
            </label>

            <label className="block text-sm font-semibold text-forest-900">
              Password
              <input
                type="password"
                name="password"
                autoComplete="new-password"
                required
                minLength={12}
                maxLength={128}
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value)
                  setError('')
                }}
                className="mt-2 h-12 w-full rounded-xl border border-forest-900/15 bg-white px-4 font-normal outline-none transition focus:border-emerald-700 focus:ring-4 focus:ring-emerald-700/10"
              />
              <span className="mt-1.5 block text-xs font-normal text-forest-700/60">
                Use at least 12 characters.
              </span>
            </label>

            {error && (
              <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-forest-900 px-5 text-sm font-bold text-white transition hover:bg-forest-800 disabled:cursor-wait disabled:opacity-70"
            >
              {submitting ? (
                <LoaderCircle size={17} className="animate-spin" aria-hidden="true" />
              ) : (
                <>
                  Create account
                  <ArrowRight size={16} aria-hidden="true" />
                </>
              )}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-forest-700/70">
            <Link to="/" className="font-bold text-forest-900 underline-offset-4 hover:underline">
              Return to the EdgeCrop home page
            </Link>
          </p>
        </div>
      </section>

      <aside className="relative hidden overflow-hidden bg-forest-950 lg:block">
        <img
          src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1400&q=85"
          alt="Sunlit green fields"
          className="absolute inset-0 size-full object-cover opacity-55"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-forest-950 via-forest-950/25 to-forest-950/10" />
        <div className="absolute bottom-16 left-12 right-12 text-white">
          <p className="text-xs font-extrabold uppercase tracking-[0.2em] text-emerald-200">
            EdgeCrop
          </p>
          <h2 className="mt-4 max-w-lg text-4xl font-semibold leading-tight tracking-[-0.04em]">
            Detect Early. Predict Smarter. Grow Better.
          </h2>
          <p className="mt-4 max-w-md text-sm leading-6 text-white/75">
            Keep your farm records private and your growing decisions grounded in real observations.
          </p>
        </div>
      </aside>
    </main>
  )
}
