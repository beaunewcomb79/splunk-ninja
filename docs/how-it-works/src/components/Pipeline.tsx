import { AGENTS } from '../data/agents'
import { Glyph } from './Glyph'
import { Preview } from './Preview'
import { Stations } from './Stations'
import { usePlayer } from './usePlayer'

export function Pipeline() {
  const { at, playing, pick, toggle } = usePlayer(AGENTS.length, 3600)
  const a = AGENTS[at]
  return (
    <section id="agents" className="wrap pt-28 max-[760px]:pt-20" aria-labelledby="agents-title">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h2 id="agents-title" className="t-2">One dashboard, five specialists</h2>
          <p className="lede mt-4">Each one does its part and hands the file on. Watch the same dashboard change as it moves down the line.</p>
        </div>
        <button type="button" className="am-btn" onClick={toggle}>{playing ? 'Pause' : at === AGENTS.length - 1 ? 'Build it again' : 'Run the build'}</button>
      </div>
      <div className="mt-12"><Stations names={AGENTS.map((x) => x.name)} at={at} onPick={pick} label="Agents in order" /></div>
      <div className="mt-6 grid items-center gap-x-16 gap-y-8 min-[900px]:grid-cols-[1fr_1.35fr]">
        <div aria-live="polite" className="min-[900px]:min-h-[330px]">
          <Glyph name={a.icon} size={52} />
          <h3 className="mt-5 text-[30px]">{a.does}</h3>
          <p className="mt-2 font-semibold text-accent">{a.name}, {a.model}</p>
          <p className="mt-4 max-w-[34em] text-muted">{a.detail}</p>
        </div>
        <div>
          <Preview stage={at} />
          <p className="mt-3 text-[15px] text-faint">A drawing, to show what each step changes.</p>
        </div>
      </div>
    </section>
  )
}
