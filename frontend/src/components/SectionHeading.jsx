export default function SectionHeading({
  eyebrow,
  title,
  children,
  light = false,
  centered = false,
}) {
  return (
    <div className={`${centered ? 'mx-auto text-center' : ''} max-w-3xl`}>
      <p
        className={`mb-4 text-xs font-extrabold uppercase tracking-[0.2em] ${
          light ? 'text-emerald-300' : 'text-emerald-700'
        }`}
      >
        {eyebrow}
      </p>
      <h2
        className={`text-balance text-3xl font-semibold leading-[1.12] tracking-[-0.045em] sm:text-4xl lg:text-5xl ${
          light ? 'text-white' : 'text-forest-950'
        }`}
      >
        {title}
      </h2>
      {children && (
        <p
          className={`mt-5 max-w-2xl text-base leading-7 sm:text-lg sm:leading-8 ${
            centered ? 'mx-auto' : ''
          } ${light ? 'text-white/65' : 'text-forest-800/65'}`}
        >
          {children}
        </p>
      )}
    </div>
  )
}
