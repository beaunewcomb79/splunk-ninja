import { asset } from './asset'
import { AGENTS, LESSONS } from '../data/agents'
import { ArchitectureMap } from './ArchitectureMap'
import { AgentArt } from './AgentArt'
import { CostRing } from './CostRing'
import { STOPS } from './Learning'
import { LessonLine } from './LessonLine'
import { Preview } from './Preview'

/** Still versions for the README and slides: ?still=architecture and ?still=agents. Screenshot the #still element. */
const noop = () => {}

function Frame({ title, sub, children }: { title: string; sub: string; children: React.ReactNode }) {
  return (
    <main id="still" className="w-[1296px] px-[60px] pt-[52px] pb-[56px]">
      <header className="flex items-end justify-between gap-10">
        <div><h1 className="text-[52px]">{title}</h1><p className="mt-3 text-[20px] text-muted">{sub}</p></div>
        <p className="am-wordmark text-[26px]">autoMETA<span className="am-dot">.</span></p>
      </header>
      {children}
    </main>
  )
}

export function ArchitectureStill() {
  return (
    <Frame title="How Splunk Ninja works" sub="From the Splunk search head, through the agent gateway, to Claude and back.">
      <div className="mt-10"><ArchitectureMap all /></div>
      <div className="mt-10 grid grid-cols-[1.62fr_1fr] gap-10">
        <figure><CostRing><img className="shot" src={asset('shots/builds.webp')} alt="" /></CostRing><figcaption className="mt-3 text-[17px] text-muted">Every build is listed with its version, theme and cost.</figcaption></figure>
        <figure><img className="shot h-[294px] object-cover object-top" src={asset('shots/overview.webp')} alt="" /><figcaption className="mt-3 text-[17px] text-muted">The finished dashboard, open in Splunk.</figcaption></figure>
      </div>
    </Frame>
  )
}

export function AgentsStill() {
  return (
    <Frame title="One dashboard, five specialists" sub="Each one does its part and hands the file on. Every lesson goes back into their instructions.">
      <ol className="mt-12 grid grid-cols-5 gap-6">
        {AGENTS.map((a, i) => (
          <li key={a.name}>
            <div className="grid justify-items-start gap-3"><AgentArt name={a.name} size={92} /><b className="text-[21px] font-[660]">{a.name}</b></div>
            <div className="relative my-5 h-[2px] bg-accent">
              <span className="absolute -top-[6px] left-0 h-[14px] w-[14px] rounded-full bg-accent" />
              {i < 4 && <span className="absolute -right-6 h-[2px] w-6 bg-accent" />}
            </div>
            <Preview stage={i} />
            <p className="mt-4 text-[17px] leading-[1.35] font-semibold">{a.does}</p>
            <p className="mt-2 text-[15px] text-muted">{a.model}</p>
          </li>
        ))}
      </ol>
      <section className="mt-14 rounded-[22px] bg-well px-9 pt-8 pb-9">
        <div className="flex items-center gap-7">
          <img src={asset('icons/learning.webp')} alt="" width="104" height="104" />
          <div><h2 className="text-[34px]">Mistakes turn into rules</h2><p className="mt-2 text-[18px] text-muted">The self-learning loop, with a real lesson from the agents&rsquo; files.</p></div>
        </div>
        <div className="mt-6"><LessonLine run={0} onStep={noop} /></div>
        <ol className="grid grid-cols-4 gap-7">
          {LESSONS[0].steps.map((t, i) => (
            <li key={t}>
              <b className="text-[19px] font-[660]">{STOPS[i]}</b><p className="mt-1 text-[16px] leading-[1.45] text-muted">{t}</p>
            </li>
          ))}
        </ol>
        <div className="mt-7 flex items-center gap-6">
          <img src={asset('icons/folder.webp')} alt="" width="76" height="74" />
          <p className="font-mono text-[16px] leading-[1.6]"><span className="text-muted">{LESSONS[0].file}</span><br /><span className="text-ok">+ {LESSONS[0].rule} (learned: {LESSONS[0].date})</span></p>
        </div>
      </section>
    </Frame>
  )
}
