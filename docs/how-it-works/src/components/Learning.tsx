import { asset } from './asset'
import { useCallback, useState } from 'react'
import { LESSONS } from '../data/agents'
import { LessonLine } from './LessonLine'

export const STOPS = ['Caught', 'Fixed', 'Written down', 'Remembered']

export function Learning() {
  const [pick, setPick] = useState(0)
  const [run, setRun] = useState(0)
  const [at, setAt] = useState(3)
  const onStep = useCallback((i: number) => setAt(i), [])
  const lesson = LESSONS[pick]
  const send = (i: number) => { setPick(i); setAt(0); setRun((r) => r + 1) }
  return (
    <section id="learning" className="wrap pt-28 max-[760px]:pt-20" aria-labelledby="learn-title">
      <div className="flex items-start justify-between gap-10">
        <div>
          <h2 id="learn-title" className="t-2 max-w-[13em]">Mistakes turn into rules</h2>
          <p className="lede mt-4">When something breaks, the fix is only half the job. The agent also writes the lesson into the instructions the agents read before they start. Send a mistake through.</p>
        </div>
        <img src={asset('icons/learning.webp')} alt="" width="150" height="150" className="shrink-0 max-[760px]:hidden" />
      </div>
      <div className="mt-8 flex flex-wrap gap-3" role="group" aria-label="Pick a mistake">
        {LESSONS.map((l, i) => (
          <button key={l.ask} type="button" className={`am-btn ${pick === i ? '!text-accent' : ''}`} aria-pressed={pick === i} onClick={() => send(i)}>{l.ask}</button>
        ))}
      </div>
      <div className="mt-8"><LessonLine run={run} onStep={onStep} /></div>
      <ol className="grid gap-x-7 gap-y-5 min-[760px]:grid-cols-4" aria-live="polite">
        {lesson.steps.map((t, i) => (
          <li key={t} style={{ opacity: i <= at ? 1 : 0.45, transition: 'opacity 250ms' }}>
            <b className="font-[640]">{STOPS[i]}</b>
            <p className="mt-1 text-[16px] leading-[1.5] text-muted">{t}</p>
          </li>
        ))}
      </ol>
      <Rule pick={pick} show={at >= 2} />
      <p className="mt-6 max-w-[46em] text-muted">The lessons are plain text files kept in Git. You can read them, change them or undo one, and there is no model to retrain.</p>
      <p className="mt-3 text-[15px] text-faint">The rules and dates are real lines from the agents&rsquo; files. The builds around them are examples.</p>
    </section>
  )
}

export function Rule({ pick, show = true }: { pick: number; show?: boolean }) {
  const l = LESSONS[pick]
  return (
    <figure className="mt-9 flex items-center gap-7 max-[760px]:block">
      <img src={asset('icons/folder.webp')} alt="" width="104" height="102" className="shrink-0 max-[760px]:hidden" />
      <div className="min-w-0 flex-1">
        <figcaption className="mb-2 font-mono text-[14px] break-all text-muted">{l.file}</figcaption>
        <pre className="code whitespace-pre-wrap" style={{ opacity: show ? 1 : 0.25, transition: 'opacity 400ms' }}><span className="text-ok">+ {l.rule}</span>{'\n'}<span className="text-ok">  (learned: {l.date})</span></pre>
      </div>
    </figure>
  )
}
