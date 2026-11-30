import { ArrowUpRight, Menu, X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Brand from './Brand.jsx'

const links = [
  { href: '#platform', label: 'Platform' },
  { href: '#how-it-works', label: 'How it works' },
  { href: '#benefits', label: 'Why EdgeCrop' },
]

export default function SiteNav() {
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = () => setMenuOpen(false)

  return (
    <header className="sticky top-0 z-50 border-b border-forest-900/5 bg-cream/90 backdrop-blur-xl">
      <div className="relative mx-auto flex max-w-7xl items-center justify-between px-5 py-3.5 sm:px-8 lg:px-10">
        <Brand />

        <nav aria-label="Main navigation" className="hidden items-center gap-9 md:flex">
          {links.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-sm font-semibold text-forest-800/75 transition-colors hover:text-emerald-700"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-5 md:flex">
          <Link
            to="/app"
            className="text-sm font-bold text-forest-900 transition-colors hover:text-emerald-700"
          >
            Workspace
          </Link>
          <Link
            to="/app"
            className="inline-flex items-center gap-2 rounded-full bg-forest-900 px-5 py-3 text-sm font-bold text-white transition hover:bg-emerald-800"
          >
            Get started <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </div>

        <button
          type="button"
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          onClick={() => setMenuOpen((open) => !open)}
          className="grid size-11 place-items-center rounded-full border border-forest-900/10 text-forest-900 md:hidden"
        >
          {menuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>

        <nav
          id="mobile-navigation"
          aria-label="Mobile navigation"
          className={`absolute inset-x-0 top-full border-b border-forest-900/10 bg-cream px-5 pb-5 pt-2 shadow-xl md:hidden ${
            menuOpen ? 'block' : 'hidden'
          }`}
        >
          <div className="flex flex-col">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={closeMenu}
                className="border-b border-forest-900/5 py-4 text-sm font-semibold text-forest-800"
              >
                {link.label}
              </a>
            ))}
            <Link
              to="/app"
              onClick={closeMenu}
              className="mt-4 inline-flex items-center justify-center gap-2 rounded-full bg-forest-900 px-5 py-3.5 text-sm font-bold text-white"
            >
              Get started <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </div>
        </nav>
      </div>
    </header>
  )
}
