import { ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import Brand from './Brand.jsx'

export default function SiteFooter() {
  return (
    <footer className="bg-[#0d2b20] text-white">
      <div className="mx-auto grid max-w-7xl gap-10 px-5 py-12 sm:px-8 md:grid-cols-[1fr_auto] md:items-end lg:px-10">
        <div>
          <Brand light />
          <p className="mt-4 max-w-md text-sm leading-6 text-white/55">
            Thoughtful tools for understanding the conditions around every
            growing season.
          </p>
        </div>
        <div className="flex flex-wrap gap-x-7 gap-y-3 text-sm font-semibold text-white/70">
          <a className="transition hover:text-white" href="#platform">
            Platform
          </a>
          <a className="transition hover:text-white" href="#how-it-works">
            How it works
          </a>
          <Link className="inline-flex items-center gap-1 transition hover:text-white" to="/app">
            Workspace <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        </div>
        <div className="border-t border-white/10 pt-5 text-xs text-white/45 md:col-span-2">
          © {new Date().getFullYear()} EdgeCrop. Detect Early. Predict Smarter. Grow Better.
        </div>
      </div>
    </footer>
  )
}
