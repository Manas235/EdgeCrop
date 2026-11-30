import {
  Activity,
  Bell,
  ChartColumn,
  ChevronLeft,
  ChevronRight,
  CloudSun,
  Layers3,
  Leaf,
  Lightbulb,
  LayoutDashboard,
  MapPinned,
  Radio,
  ScanSearch,
  Sprout,
  Wheat,
  X,
} from 'lucide-react'
import { useEffect } from 'react'
import { NavLink } from 'react-router-dom'

const sections = [
  {
    label: 'WORKSPACE',
    items: [{ label: 'Overview', to: '/app', icon: LayoutDashboard }],
  },
  {
    label: 'FARM MANAGEMENT',
    items: [
      { label: 'Farms', to: '/app/farms', icon: MapPinned },
      { label: 'Crop Monitoring', to: '/app/crops', icon: Sprout },
      { label: 'Sensor Monitoring', to: '/app/sensors', icon: Radio },
    ],
  },
  {
    label: 'INTELLIGENCE',
    items: [
      { label: 'Disease Detection', to: '/app/disease-detection', icon: ScanSearch },
      { label: 'Risk Prediction', to: '/app/risk-prediction', icon: CloudSun },
      { label: 'Sensor Fusion', to: '/app/sensor-fusion', icon: Layers3 },
    ],
  },
  {
    label: 'INSIGHTS',
    items: [
      { label: 'Alerts', to: '/app/alerts', icon: Bell },
      { label: 'Recommendations', to: '/app/recommendations', icon: Lightbulb },
      { label: 'Analytics', to: '/app/analytics', icon: ChartColumn },
    ],
  },
]

function BrandLink({ collapsed }) {
  return (
    <NavLink
      to="/"
      aria-label="EdgeCrop home"
      className={`flex h-12 items-center gap-3 text-white ${collapsed ? 'lg:justify-center' : ''}`}
    >
      <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-sage-500 text-forest-950 shadow-sm">
        <Leaf size={21} strokeWidth={2.2} aria-hidden="true" />
      </span>
      <span className={`font-display text-xl font-extrabold tracking-[-0.06em] ${collapsed ? 'lg:hidden' : ''}`}>
        edge<span className="text-sage-500">crop</span>
      </span>
    </NavLink>
  )
}

function SidebarLink({ item, collapsed, onNavigate }) {
  const Icon = item.icon

  return (
    <NavLink
      to={item.to}
      end={item.to === '/app'}
      title={collapsed ? item.label : undefined}
      aria-label={collapsed ? item.label : undefined}
      onClick={onNavigate}
      className={({ isActive }) =>
        `group relative flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition-colors duration-150 ${
          isActive
            ? 'bg-white/[0.11] text-white before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-sage-500'
            : 'text-white/65 hover:bg-white/[0.06] hover:text-white'
        } ${collapsed ? 'lg:justify-center lg:px-2' : ''}`
      }
    >
      <Icon size={18} strokeWidth={1.9} aria-hidden="true" />
      <span className={collapsed ? 'lg:hidden' : ''}>{item.label}</span>
    </NavLink>
  )
}

export default function Sidebar({ collapsed, mobileOpen, onToggle, onClose }) {
  useEffect(() => {
    if (!mobileOpen) return undefined

    function handleKeyDown(event) {
      if (event.key === 'Escape') onClose()
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [mobileOpen, onClose])

  return (
    <>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          onClick={onClose}
          className="fixed inset-0 z-40 cursor-default bg-forest-950/55 backdrop-blur-[2px] lg:hidden"
        />
      )}
      <aside
        id="workspace-sidebar"
        aria-label="Workspace navigation"
        className={`fixed inset-y-0 left-0 z-50 flex w-[17rem] flex-col bg-forest-950 px-3 pb-4 pt-5 text-white shadow-2xl transition-[width,transform] duration-200 ease-out lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        } ${collapsed ? 'lg:w-[5.25rem]' : 'lg:w-[17rem]'}`}
      >
        <div className={`mb-7 flex items-center justify-between px-2 ${collapsed ? 'lg:justify-center' : ''}`}>
          <BrandLink collapsed={collapsed} />
          <button
            type="button"
            aria-label="Close navigation"
            onClick={onClose}
            className="grid size-9 place-items-center rounded-lg text-white/60 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-sage-500 lg:hidden"
          >
            <X size={19} aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Application navigation" className="min-h-0 flex-1 space-y-6 overflow-y-auto px-1">
          {sections.map((section) => (
            <div key={section.label}>
              {(!collapsed || mobileOpen) && (
                <p className="mb-2 px-3 text-[0.62rem] font-extrabold tracking-[0.15em] text-white/35">
                  {section.label}
                </p>
              )}
              <div className="space-y-1">
                {section.items.map((item) => (
                  <SidebarLink
                    key={item.to}
                    item={item}
                    collapsed={collapsed}
                    onNavigate={onClose}
                  />
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="mt-4 border-t border-white/10 pt-4">
          {(!collapsed || mobileOpen) && (
            <div className="mb-3 rounded-xl border border-white/10 bg-white/[0.04] p-3">
              <div className="flex items-center gap-2 text-xs font-bold text-white/75">
                <Wheat size={15} className="text-emerald-300" aria-hidden="true" />
                Personal workspace
              </div>
              <p className="mt-1.5 text-[0.68rem] leading-5 text-white/50">
                Add your farms to begin organizing field information.
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={onToggle}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className={`hidden min-h-11 w-full items-center gap-3 rounded-xl px-3 text-sm font-semibold text-white/55 transition hover:bg-white/[0.06] hover:text-white lg:flex ${
              collapsed ? 'justify-center px-2' : ''
            }`}
          >
            {collapsed ? <ChevronRight size={19} /> : <ChevronLeft size={19} />}
            {!collapsed && <span>Collapse sidebar</span>}
          </button>
          <div className="mt-3 flex justify-center text-[0.62rem] font-medium tracking-wide text-white/35 lg:hidden">
            EDGE CROP · FIELD INTELLIGENCE
          </div>
        </div>
      </aside>
    </>
  )
}
