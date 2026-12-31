import { useRef } from 'react'
import { AGENTS } from '../data/agents'
import { AGENT_STEPS, STEPS } from '../data/architecture'
import { AgentArt } from './AgentArt'
import { ArchitectureMap } from './ArchitectureMap'
import { asset } from './asset'
import { CostRing } from './CostRing'
import { Preview } from './Preview'
import { Stations } from './Stations'
import { usePlayer } from './usePlayer'

/** The top of the page: five agents, what the picked one does, and the diagram showing where it works. */
export function Agents() {
  const { at, playing, pick, toggle } = usePlayer(STEPS.length, 4600, AGENT_STEPS[0])
  const boxes = useRef<HTMLUListElement>(null)
  const detail = useRef<HTMLDivElement>(null)
  const map = useRef<HTMLDivElement>(null)
  const step = STEPS[at]

  const choose = (i: number) => {
    pick(AGENT_STEPS[i])
    const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' as const : 'smooth' as const
    // Boxes stacked (narrow screen): bring the description into view. Boxes in a row: if the diagram
    // starts low on the screen, bring the row to the top so the boxes, words and diagram show together.
    if (window.innerWidth <= 1000) detail.current?.scrollIntoView({ block: 'nearest', behavior })
    else if ((map.current?.getBoundingClientRect().top ?? 0) > window.innerHeight * 0.55) boxes.current?.scrollIntoView({ block: 'start', behavior })
  }

  return (
    <section id="agents" className="wrap pt-10 max-[760px]:pt-8" aria-label="The agents and what each one does">
      <ul ref={boxes} className="agents">
        {AGENTS.map((a, i) => {
          const on = step.agent === i
          return (
            <li key={a.name} data-done={at > AGENT_STEPS[i]}>
              <button type="button" aria-pressed={on} aria-controls="agent-detail" onClick={() => choose(i)}>
                <AgentArt name={a.name} />
                <span><b>{a.name}</b><small>{a.does}</small></span>
              </button>
            </li>
          )
        })}
      </ul>

      <div id="agent-detail" ref={detail} className="mt-6 grid scroll-mb-8 gap-x-16 gap-y-3 min-[900px]:min-h-[106px] min-[900px]:grid-cols-[1fr_1.35fr]" aria-live="polite">
        <div>
          <p className="font-semibold text-accent">{step.agent === undefined ? step.name : `${step.name}, ${AGENTS[step.agent].model}`}</p>
          <h2 className="mt-1 text-[30px] max-[760px]:text-[26px]">{step.title}</h2>
        </div>
        <p className="max-w-[40em] text-[18px] text-muted">{step.body}</p>
      </div>

      <div id="architecture" ref={map} className="mt-6"><ArchitectureMap nodes={step.nodes} wires={step.wires} doing={step.doing} /></div>

      <div className="mt-8 flex items-start gap-10 max-[900px]:flex-col max-[900px]:gap-6">
        <div className="min-w-0 flex-1 max-[900px]:w-full"><Stations names={STEPS.map((s) => s.name)} at={at} onPick={pick} label="The whole request, step by step" /></div>
        <button type="button" className="am-btn am-btn-primary shrink-0 min-[901px]:-mt-3 max-[900px]:order-first" onClick={toggle}>{playing ? 'Pause' : at === STEPS.length - 1 ? 'Play again' : 'Play it all'}</button>
      </div>

      <div className="mt-10 grid items-start gap-x-16 gap-y-8 min-[900px]:min-h-[430px] min-[900px]:grid-cols-[1.35fr_1fr]">
        {step.agent !== undefined && (
          <figure>
            <Preview stage={step.agent} />
            <figcaption className="mt-3 text-[15px] text-faint">The dashboard after this step. A drawing, to show what changes.</figcaption>
          </figure>
        )}
        {step.shot && <CostRing on={!!step.shot.ring}><img className="shot" src={asset(`shots/${step.shot.src}.webp`)} alt={step.shot.alt} /></CostRing>}
        {step.code && (
          <figure>
            <figcaption className="mb-3 text-[15px] font-semibold">{step.code.label}</figcaption>
            <pre className="code whitespace-pre-wrap">{step.code.text}</pre>
            {step.agent !== undefined && <p className="mt-3 font-mono text-[14px] break-all text-faint">{AGENTS[step.agent].file}</p>}
          </figure>
        )}
      </div>
    </section>
  )
}
