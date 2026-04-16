import { useNavigate } from 'react-router-dom'
import { LayoutGrid, Palette, Wand2, ShieldCheck, Rocket, Bot } from 'lucide-react'
import { NinjaHero } from '@/components/interview/NinjaHero'

const FEATURES = [
  {
    icon: Wand2,
    title: 'AI-Powered Creation',
    desc: 'Describe what you want in plain English. The Ninja interview refines your vision, then agents build it — SPL queries, visualizations, layout, and theme.',
  },
  {
    icon: LayoutGrid,
    title: 'Smart Command Forms',
    desc: 'Each command gets a purpose-built form. Create, Deploy, Optimize, Validate, Theme — all with contextual dropdowns and intelligent defaults.',
  },
  {
    icon: Palette,
    title: 'Live Theme Carousel',
    desc: 'Browse themes with real-time mini dashboard previews. Pick a vibe, see it instantly — ocean glass, midnight purple, arctic frost, and more.',
  },
  {
    icon: Bot,
    title: '6-Agent Pipeline',
    desc: 'Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy. Watch each agent light up as it works, with live chat bubbles showing progress.',
  },
  {
    icon: ShieldCheck,
    title: 'Auto-Validation',
    desc: 'Every dashboard is validated against 50+ structural checks before deployment. No broken panels, no orphaned searches, no anti-patterns.',
  },
  {
    icon: Rocket,
    title: 'One-Click Deploy',
    desc: 'Deploy to any Splunk app with a single click. Nav bar updated, views reloaded, no restart needed. Your dashboard is live in seconds.',
  },
]

export function OverviewView() {
  const navigate = useNavigate()

  return (
    <div className="flex flex-col gap-[32px] max-w-[900px] mx-auto">
      {/* Hero section */}
      <div className="flex flex-col items-center text-center gap-[16px] pt-[24px]">
        <NinjaHero size={140} />
        <h1 className="text-[28px] font-bold text-foreground leading-tight">
          Splunk Ninja
        </h1>
        <p className="text-[16px] text-muted-foreground leading-relaxed max-w-[600px]">
          Your AI-powered dashboard factory. Describe what you need, answer a few questions,
          and watch a team of specialized agents build, optimize, theme, validate, and deploy
          your Splunk dashboard — all from this UI.
        </p>

        {/* CTA */}
        <button
          type="button"
          onClick={() => navigate('/dashboards')}
          className="mt-[8px] px-[32px] py-[14px] text-[16px] font-bold rounded-xl bg-primary text-primary-foreground hover:bg-primary/80 transition-all shadow-lg shadow-primary/20 hover:shadow-xl hover:shadow-primary/30 hover:scale-[1.02] active:scale-[0.98]"
        >
          Start Building
        </button>
      </div>

      {/* Feature grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-[16px]">
        {FEATURES.map((f) => (
          <div
            key={f.title}
            className="glass-panel rounded-lg p-[20px] flex flex-col gap-[8px]"
          >
            <div className="flex items-center gap-[8px]">
              <f.icon size={20} className="text-primary shrink-0" />
              <h3 className="text-[14px] font-semibold text-foreground">{f.title}</h3>
            </div>
            <p className="text-[13px] text-muted-foreground leading-[1.5]">{f.desc}</p>
          </div>
        ))}
      </div>

      {/* Footer tagline */}
      <p className="text-center text-[13px] text-muted-foreground pb-[24px]">
        Built with Claude agents, Framer Motion, and a whole lot of glass neumorphism.
      </p>
    </div>
  )
}
