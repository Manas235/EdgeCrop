export default function FeatureCard({ icon: Icon, title, children, className = '' }) {
  return (
    <article
      className={`rounded-[1.75rem] border border-forest-900/[0.07] bg-white p-6 shadow-[0_12px_40px_-32px_rgba(16,54,38,0.3)] sm:p-8 ${className}`}
    >
      <span className="mb-7 grid size-12 place-items-center rounded-2xl bg-emerald-50 text-emerald-800">
        <Icon size={22} strokeWidth={1.8} aria-hidden="true" />
      </span>
      <h3 className="text-xl font-bold tracking-tight text-forest-950">{title}</h3>
      <p className="mt-3 text-sm leading-6 text-forest-800/65 sm:text-base sm:leading-7">
        {children}
      </p>
    </article>
  )
}
