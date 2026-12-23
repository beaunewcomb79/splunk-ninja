import { Glyph, icon, isGlyph } from './Glyph'

const TIERS: { where: string; note: string; items: [string, string, string][] }[] = [
  { where: 'In Splunk', note: 'A normal Splunk app. Works with Splunk Enterprise 9.4 and later.', items: [
    ['react', 'React 19', 'The interface'], ['typescript-icon', 'TypeScript', 'Typed end to end'], ['tailwindcss-icon', 'Tailwind CSS 4', 'Styling'], ['shadcn', 'shadcn/ui', 'Controls'], ['vitejs-original', 'Vite', 'Builds the bundle'], ['database', 'KV Store', 'Builds and cost'],
  ] },
  { where: 'In the gateway', note: 'One service, on its own server or beside Splunk.', items: [
    ['python', 'Python 3.11', 'The runtime'], ['fastapi-icon', 'FastAPI', 'REST and streaming'], ['stream', 'Server-Sent Events', 'Live progress'], ['docker-icon', 'Docker', 'How it ships'], ['claude-icon', 'Claude Agent SDK', 'Dashboard agents'], ['anthropic', 'Anthropic SDK', 'ML alert agents'],
  ] },
  { where: 'Between them', note: 'Open standards, so you can see what goes back and forth.', items: [
    ['mcp', 'Model Context Protocol', 'Agents to Splunk'], ['activity', 'HTTP Event Collector', 'Activity back to Splunk'], ['git-original', 'Git', 'Instructions and lessons'],
  ] },
]

export function Stack() {
  return (
    <section id="stack" className="wrap pt-28 max-[760px]:pt-20" aria-labelledby="stack-title">
      <h2 id="stack-title" className="t-2">What it&rsquo;s built with</h2>
      <ul className="rows mt-12">
        {TIERS.map((t) => (
          <li key={t.where}>
            <div><h3 className="text-[26px]">{t.where}</h3><p className="mt-3 max-w-[20em] text-muted">{t.note}</p></div>
            <ul className="grid grid-cols-2 gap-x-6 gap-y-7 min-[640px]:grid-cols-3">
              {t.items.map(([mark, name, role]) => (
                <li key={name} className="flex items-center gap-4">
                  {isGlyph(mark) ? <Glyph name={mark} size={36} /> : <img src={icon(mark)} alt="" className="h-9 w-9 shrink-0 object-contain" />}
                  <span className="min-w-0 leading-[1.3]"><b className="block text-[16px] font-[640]">{name}</b><span className="text-[14.5px] text-muted">{role}</span></span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  )
}
