import { asset } from './asset'
import { STEPS } from '../data/architecture'
import { ArchitectureMap } from './ArchitectureMap'
import { Stations } from './Stations'
import { usePlayer } from './usePlayer'
import { CostRing } from './CostRing'

export function Architecture() {
  const { at, playing, pick, toggle } = usePlayer(STEPS.length, 4600)
  const step = STEPS[at]
  return (
    <section id="architecture" className="wrap pt-20 max-[760px]:pt-14" aria-labelledby="arch-title">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h2 id="arch-title" className="t-2">Follow one request</h2>
          <p className="lede mt-4">Seven stops, from the box you type in to the dashboard you open. Press play, or pick a stop.</p>
        </div>
        <button type="button" className="am-btn am-btn-primary" onClick={toggle}>{playing ? 'Pause' : at === STEPS.length - 1 ? 'Play again' : 'Play the request'}</button>
      </div>
      <div className="mt-12"><Stations names={STEPS.map((s) => s.name)} at={at} onPick={pick} label="Stops on the way" /></div>
      <div className="flex flex-col">
      <div className="mt-6 max-[1000px]:order-2 max-[1000px]:mt-10"><ArchitectureMap nodes={step.nodes} wires={step.wires} /></div>
      <div className="mt-10 grid items-start max-[1000px]:mt-6 gap-x-16 gap-y-8 min-[900px]:min-h-[430px] min-[900px]:grid-cols-[1fr_1.35fr]" aria-live="polite">
        <div>
          <h3 className="text-[28px]">{step.title}</h3>
          <p className="mt-4 max-w-[34em] text-muted">{step.body}</p>
        </div>
        {step.shot && (
          <CostRing on={!!step.shot.ring}><img className="shot" src={asset(`shots/${step.shot.src}.webp`)} alt={step.shot.alt} /></CostRing>
        )}
        {step.code && (
          <figure>
            <figcaption className="mb-3 text-[15px] font-semibold">{step.code.label}</figcaption>
            <pre className="code">{step.code.text}</pre>
          </figure>
        )}
      </div>
      </div>
    </section>
  )
}
