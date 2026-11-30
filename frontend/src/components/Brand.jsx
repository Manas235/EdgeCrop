import { Leaf } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function Brand({ light = false }) {
  return (
    <Link
      to="/"
      aria-label="EdgeCrop home"
      className={`group inline-flex items-center gap-2.5 ${
        light ? 'text-white' : 'text-forest-950'
      }`}
    >
      <span className="grid size-10 place-items-center rounded-2xl bg-emerald-700 text-white shadow-sm transition-transform group-hover:-rotate-6">
        <Leaf size={21} strokeWidth={2.2} aria-hidden="true" />
      </span>
      <span className="text-[1.35rem] font-extrabold tracking-[-0.06em]">
        edge<span className={light ? 'text-emerald-300' : 'text-emerald-700'}>crop</span>
      </span>
    </Link>
  )
}
