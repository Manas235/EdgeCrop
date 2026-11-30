import {
  ArrowDown,
  ArrowRight,
  Camera,
  Check,
  CircleAlert,
  CloudSun,
  Droplets,
  Eye,
  Leaf,
  Layers3,
  ScanSearch,
  ShieldCheck,
  Sprout,
  Sun,
  Thermometer,
  Waves,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import FeatureCard from '../components/FeatureCard.jsx'
import SectionHeading from '../components/SectionHeading.jsx'
import SiteFooter from '../components/SiteFooter.jsx'
import SiteNav from '../components/SiteNav.jsx'

const platformFeatures = [
  {
    icon: Layers3,
    title: 'See the whole field',
    text: 'Bring crop observations and environmental context into one considered view.',
  },
  {
    icon: Eye,
    title: 'Understand what changed',
    text: 'Keep observations grounded in where they came from and when they were recorded.',
  },
  {
    icon: ShieldCheck,
    title: 'Keep the reasoning clear',
    text: 'Designed for assessments that explain their evidence—and call out missing information.',
  },
]

const environmentSignals = [
  { icon: Droplets, label: 'Soil moisture' },
  { icon: Thermometer, label: 'Temperature' },
  { icon: CloudSun, label: 'Relative humidity' },
  { icon: Sun, label: 'Light intensity' },
  { icon: Waves, label: 'VPD & dew point' },
]

const steps = [
  {
    number: '01',
    title: 'Connect your context',
    text: 'Organize farms, zones, crops, and the devices or observations that belong to them.',
  },
  {
    number: '02',
    title: 'Observe what matters',
    text: 'Collect environmental measurements and crop imagery without filling gaps with invented data.',
  },
  {
    number: '03',
    title: 'Review with clarity',
    text: 'Bring signals together into assessments that make their evidence and limitations visible.',
  },
]

function HeroSection() {
  return (
    <section className="overflow-hidden bg-cream">
      <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 pb-16 pt-12 sm:px-8 sm:pb-20 lg:grid-cols-[0.92fr_1.08fr] lg:gap-14 lg:px-10 lg:pb-24 lg:pt-16">
        <div className="reveal relative z-10">
          <p className="mb-6 inline-flex items-center gap-2 rounded-full border border-emerald-900/10 bg-white/70 px-4 py-2 text-[0.68rem] font-extrabold uppercase tracking-[0.16em] text-emerald-800 shadow-sm">
            <span className="size-2 rounded-full bg-emerald-500" />
            Agricultural intelligence, grounded in the field
          </p>
          <h1 className="max-w-2xl text-balance text-[2.9rem] font-semibold leading-[1.04] tracking-[-0.065em] text-forest-950 sm:text-6xl lg:text-[4.35rem]">
            Detect Early.
            <br />
            <span className="text-emerald-700">Predict Smarter.</span>
            <br />
            Grow Better.
          </h1>
          <p className="mt-6 max-w-xl text-base leading-7 text-forest-800/70 sm:text-lg sm:leading-8">
            A clearer view of crop health starts with the conditions around it.
            EdgeCrop brings environmental monitoring and visual crop
            observations together—so every decision has more context.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              to="/app"
              className="inline-flex items-center justify-center gap-2 rounded-full bg-forest-900 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-forest-950/10 transition hover:-translate-y-0.5 hover:bg-emerald-800"
            >
              Get started <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <a
              href="#platform"
              className="inline-flex items-center justify-center gap-2 rounded-full border border-forest-900/15 bg-white/60 px-6 py-3.5 text-sm font-bold text-forest-900 transition hover:border-emerald-700/40 hover:bg-white"
            >
              Explore the platform <ArrowDown size={16} aria-hidden="true" />
            </a>
          </div>
          <div className="mt-9 flex items-center gap-3 text-xs font-semibold text-forest-800/55">
            <span className="flex -space-x-2">
              <span className="grid size-8 place-items-center rounded-full border-2 border-cream bg-emerald-100 text-emerald-800">
                <Leaf size={14} aria-hidden="true" />
              </span>
              <span className="grid size-8 place-items-center rounded-full border-2 border-cream bg-lime-100 text-lime-800">
                <Sun size={14} aria-hidden="true" />
              </span>
              <span className="grid size-8 place-items-center rounded-full border-2 border-cream bg-stone-200 text-forest-800">
                <Droplets size={14} aria-hidden="true" />
              </span>
            </span>
            Built around real observations, not synthetic readings
          </div>
        </div>

        <div className="reveal reveal-delay-1 relative min-h-[25rem] sm:min-h-[33rem]">
          <div className="absolute -right-10 -top-10 size-44 rounded-full bg-lime-200/50 blur-3xl" />
          <div className="absolute -bottom-8 -left-8 size-52 rounded-full bg-emerald-200/60 blur-3xl" />
          <div className="relative h-full min-h-[25rem] overflow-hidden rounded-[2rem] bg-emerald-950 shadow-[0_35px_80px_-40px_rgba(16,54,38,0.55)] sm:min-h-[33rem] sm:rounded-[2.5rem]">
            <img
              src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1600&q=88"
              alt="A green agricultural landscape stretching across rolling fields"
              className="absolute inset-0 size-full object-cover"
              fetchPriority="high"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-[#09261b]/80 via-[#09261b]/5 to-[#09261b]/10" />
            <div className="absolute left-5 top-5 flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3.5 py-2 text-[0.65rem] font-bold uppercase tracking-[0.15em] text-white backdrop-blur-md sm:left-7 sm:top-7">
              <span className="size-1.5 rounded-full bg-lime-300" />
              Connected perspective
            </div>
            <div className="absolute inset-x-6 bottom-6 sm:inset-x-8 sm:bottom-8">
              <div className="max-w-sm rounded-2xl border border-white/20 bg-[#0d2b20]/55 p-5 text-white backdrop-blur-xl sm:p-6">
                <p className="text-[0.65rem] font-bold uppercase tracking-[0.18em] text-emerald-200">
                  A more complete picture
                </p>
                <p className="mt-2 text-xl font-semibold leading-snug tracking-tight sm:text-2xl">
                  Crop observations meet environmental context.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

function PlatformSection() {
  return (
    <section id="platform" className="scroll-mt-24 bg-white py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8 lg:px-10">
        <div className="flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
          <SectionHeading eyebrow="One connected platform" title="Field decisions deserve the full picture.">
            EdgeCrop is designed to connect the signals that shape a growing
            environment, without losing the source or context behind them.
          </SectionHeading>
          <Link
            to="/app"
            className="inline-flex shrink-0 items-center gap-2 pb-1 text-sm font-bold text-emerald-800 transition hover:gap-3"
          >
            See the workspace <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </div>
        <div className="mt-12 grid gap-4 md:grid-cols-3">
          {platformFeatures.map((feature) => (
            <FeatureCard key={feature.title} icon={feature.icon} title={feature.title}>
              {feature.text}
            </FeatureCard>
          ))}
        </div>
      </div>
    </section>
  )
}

function DiseaseSection() {
  return (
    <section className="bg-[#f3f4ed] py-20 sm:py-28">
      <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 sm:px-8 lg:grid-cols-2 lg:gap-20 lg:px-10">
        <div className="relative min-h-[23rem] overflow-hidden rounded-[2rem] bg-emerald-950 sm:min-h-[31rem]">
          <img
            src="https://images.unsplash.com/photo-1416879595882-3373a0480b5b?auto=format&fit=crop&w=1200&q=85"
            alt="A gardener tending young green plants"
            loading="lazy"
            className="absolute inset-0 size-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-forest-950/75 via-transparent to-forest-950/5" />
          <div className="absolute bottom-5 left-5 right-5 rounded-2xl border border-white/20 bg-white/90 p-5 shadow-xl backdrop-blur sm:bottom-7 sm:left-7 sm:right-7 sm:p-6">
            <div className="flex items-start gap-4">
              <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-emerald-100 text-emerald-800">
                <ScanSearch size={21} aria-hidden="true" />
              </span>
              <div>
                <p className="text-sm font-bold text-forest-950">Visual crop assessment</p>
                <p className="mt-1 text-xs leading-5 text-forest-800/65">
                  Image analysis is model-dependent; no disease result is shown until a model is configured.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div>
          <SectionHeading eyebrow="Visual crop intelligence" title="Make every image part of the story.">
            Canopy photographs can help document visible changes over time.
            EdgeCrop is built to keep images, crop context, and future model
            results connected.
          </SectionHeading>
          <div className="mt-8 space-y-4">
            {[
              'Keep crop images organized by farm and zone.',
              'Record observations alongside growth-stage context.',
              'Show model findings only when a configured model returns them.',
            ].map((item) => (
              <div key={item} className="flex items-start gap-3 text-sm leading-6 text-forest-800/75">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-emerald-100 text-emerald-800">
                  <Check size={13} strokeWidth={3} aria-hidden="true" />
                </span>
                {item}
              </div>
            ))}
          </div>
          <div
            role="status"
            className="mt-8 inline-flex items-center gap-3 rounded-2xl border border-amber-200/80 bg-gradient-to-br from-amber-50 to-white px-4 py-3 shadow-sm shadow-amber-950/5"
          >
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-100 text-amber-700">
              <CircleAlert size={17} aria-hidden="true" />
            </span>
            <span className="flex flex-col gap-0.5">
              <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-amber-800/70">
                AI disease model
              </span>
              <span className="text-sm font-bold text-amber-950">Not configured</span>
            </span>
          </div>
        </div>
      </div>
    </section>
  )
}

function EnvironmentSection() {
  return (
    <section className="relative overflow-hidden bg-forest-950 py-20 text-white sm:py-28">
      <div className="absolute -right-32 top-0 size-[28rem] rounded-full bg-emerald-700/20 blur-[100px]" />
      <div className="relative mx-auto grid max-w-7xl gap-12 px-5 sm:px-8 lg:grid-cols-[0.85fr_1.15fr] lg:items-center lg:gap-20 lg:px-10">
        <div>
          <SectionHeading eyebrow="Environmental monitoring" title="Read the conditions around the crop." light>
            Prepare a connected view of soil and atmosphere with measurements
            from real sensors—not sample readings presented as live data.
          </SectionHeading>
          <p className="mt-7 max-w-lg text-sm leading-7 text-white/55">
            Derived measures such as vapor pressure deficit and dew point can
            add context when the required source measurements are available.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {environmentSignals.map(({ icon: Icon, label }, index) => (
            <div
              key={label}
              className={`flex min-h-28 items-center gap-4 rounded-2xl border border-white/10 bg-white/[0.045] p-5 transition hover:border-emerald-300/30 hover:bg-white/[0.08] ${
                index === environmentSignals.length - 1 ? 'sm:col-span-2' : ''
              }`}
            >
              <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-emerald-400/10 text-emerald-300">
                <Icon size={21} strokeWidth={1.8} aria-hidden="true" />
              </span>
              <div>
                <p className="font-bold text-white">{label}</p>
                <p className="mt-1 text-xs text-white/45">Context from measured conditions</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function FusionSection() {
  return (
    <section className="bg-cream py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8 lg:px-10">
        <SectionHeading
          eyebrow="Sensor fusion"
          title="More context. Clearer reasoning."
          centered
        >
          Connect environmental measurements, crop imagery, and farm metadata
          while making missing inputs visible.
        </SectionHeading>
        <div className="mt-12 grid items-stretch gap-4 lg:grid-cols-[1fr_auto_1fr_auto_1fr] lg:items-center">
          <div className="rounded-[1.75rem] border border-forest-900/10 bg-white p-6 shadow-sm sm:p-8">
            <span className="grid size-12 place-items-center rounded-2xl bg-sky-50 text-sky-800">
              <CloudSun size={23} aria-hidden="true" />
            </span>
            <p className="mt-6 text-xs font-extrabold uppercase tracking-[0.16em] text-forest-800/45">
              Environment
            </p>
            <h3 className="mt-2 text-lg font-bold text-forest-950">Measured conditions</h3>
            <p className="mt-2 text-sm leading-6 text-forest-800/60">
              Soil, air, humidity, and light observations with timestamps.
            </p>
          </div>
          <div className="hidden text-emerald-700 lg:block">
            <ArrowRight size={23} aria-hidden="true" />
          </div>
          <div className="rounded-[1.75rem] border border-forest-900/10 bg-white p-6 shadow-sm sm:p-8">
            <span className="grid size-12 place-items-center rounded-2xl bg-lime-50 text-lime-800">
              <Camera size={23} aria-hidden="true" />
            </span>
            <p className="mt-6 text-xs font-extrabold uppercase tracking-[0.16em] text-forest-800/45">
              Crop context
            </p>
            <h3 className="mt-2 text-lg font-bold text-forest-950">Images & metadata</h3>
            <p className="mt-2 text-sm leading-6 text-forest-800/60">
              Crop identity, growth stage, and visual observations when available.
            </p>
          </div>
          <div className="hidden text-emerald-700 lg:block">
            <ArrowRight size={23} aria-hidden="true" />
          </div>
          <div className="rounded-[1.75rem] bg-emerald-800 p-6 text-white shadow-xl shadow-emerald-950/10 sm:p-8">
            <span className="grid size-12 place-items-center rounded-2xl bg-white/10 text-emerald-200">
              <Layers3 size={23} aria-hidden="true" />
            </span>
            <p className="mt-6 text-xs font-extrabold uppercase tracking-[0.16em] text-emerald-200">
              Explainable assessment
            </p>
            <h3 className="mt-2 text-lg font-bold">Evidence stays attached</h3>
            <p className="mt-2 text-sm leading-6 text-white/65">
              Assessments are designed to show what supports them and what is missing.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}

function HowItWorksSection() {
  return (
    <section id="how-it-works" className="scroll-mt-24 bg-white py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8 lg:px-10">
        <SectionHeading eyebrow="A practical workflow" title="From field context to informed action.">
          Start with the farm as it is. EdgeCrop is designed to make it easier
          to organize observations and understand what they mean together.
        </SectionHeading>
        <div className="mt-12 grid gap-8 md:grid-cols-3 md:gap-5">
          {steps.map((step) => (
            <article key={step.number} className="relative border-t border-forest-900/10 pt-6">
              <p className="font-display text-sm font-extrabold tracking-[0.15em] text-emerald-700">
                {step.number}
              </p>
              <h3 className="mt-5 text-xl font-bold tracking-tight text-forest-950">{step.title}</h3>
              <p className="mt-3 max-w-sm text-sm leading-7 text-forest-800/65">{step.text}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}

function BenefitsSection() {
  const benefits = [
    {
      icon: Sprout,
      title: 'Made for real growing environments',
      text: 'Organize information around farms, zones, crops, and field conditions.',
    },
    {
      icon: ShieldCheck,
      title: 'Built for transparent decisions',
      text: 'Keep evidence, uncertainty, and missing data in view instead of hiding them.',
    },
    {
      icon: Layers3,
      title: 'Ready to bring signals together',
      text: 'Lay the groundwork for environmental, visual, and historical context in one place.',
    },
  ]

  return (
    <section id="benefits" className="scroll-mt-24 bg-[#f3f4ed] py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8 lg:px-10">
        <SectionHeading eyebrow="Why EdgeCrop" title="Useful insight starts with honest context.">
          A calm, connected workspace for teams who want to understand their
          fields—not another feed of unexplained scores.
        </SectionHeading>
        <div className="mt-11 grid gap-4 md:grid-cols-3">
          {benefits.map((benefit) => (
            <FeatureCard key={benefit.title} icon={benefit.icon} title={benefit.title} className="bg-[#fbfcf8]">
              {benefit.text}
            </FeatureCard>
          ))}
        </div>
      </div>
    </section>
  )
}

function GetStartedSection() {
  return (
    <section id="get-started" className="scroll-mt-24 bg-white px-5 py-16 sm:px-8 sm:py-24 lg:px-10">
      <div className="relative mx-auto max-w-7xl overflow-hidden rounded-[2rem] bg-emerald-800 px-6 py-12 text-white sm:px-12 sm:py-16 lg:px-16">
        <div className="absolute -right-16 -top-40 size-96 rounded-full border border-white/10" />
        <div className="absolute -right-2 -top-24 size-64 rounded-full border border-white/10" />
        <div className="relative max-w-2xl">
          <p className="text-xs font-extrabold uppercase tracking-[0.2em] text-emerald-200">
            Start with what you know
          </p>
          <h2 className="mt-4 text-balance text-3xl font-semibold leading-tight tracking-[-0.045em] sm:text-5xl">
            Grow with a clearer view of your field.
          </h2>
          <p className="mt-5 max-w-xl text-sm leading-7 text-white/70 sm:text-base">
            Explore the EdgeCrop workspace foundation. It will show real farm
            information only after it has been connected.
          </p>
          <Link
            to="/app"
            className="mt-8 inline-flex items-center gap-2 rounded-full bg-white px-6 py-3.5 text-sm font-bold text-forest-950 transition hover:-translate-y-0.5 hover:bg-emerald-50"
          >
            Open your workspace <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  )
}

export default function LandingPage() {
  return (
    <>
      <SiteNav />
      <main>
        <HeroSection />
        <PlatformSection />
        <DiseaseSection />
        <EnvironmentSection />
        <FusionSection />
        <HowItWorksSection />
        <BenefitsSection />
        <GetStartedSection />
      </main>
      <SiteFooter />
    </>
  )
}
