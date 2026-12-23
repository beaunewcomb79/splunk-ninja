import { asset } from './asset'
import { CostRing } from './CostRing'

const PATH = [
  ['Claude', 'reports the tokens each run used'],
  ['Claude Agent SDK', 'adds up the run in dollars'],
  ['Event stream', 'sends the total to your browser with the finished build'],
  ['KV Store', 'keeps it beside the dashboard, its version and its theme'],
]

export function Cost() {
  return (
    <section id="cost" className="wrap pt-28 max-[760px]:pt-20" aria-labelledby="cost-title">
      <h2 id="cost-title" className="t-2 max-w-[14em]">Every dashboard comes with its bill</h2>
      <div className="mt-12 grid items-start gap-x-16 gap-y-10 min-[960px]:grid-cols-[1.75fr_1fr]">
        <figure>
          <CostRing><img className="shot" src={asset('shots/builds.webp')} alt="The builds list in Splunk Ninja. A dashboard named acme-agent-deployment-1 shows a cost of $5.21." /></CostRing>
          <figcaption className="mt-4 text-[15px] text-faint">The builds list in the app. This seven-tab dashboard cost $5.21 to build.</figcaption>
        </figure>
        <ol>
          {PATH.map(([who, what]) => (
            <li key={who} className="border-t border-line py-4 first:border-0 first:pt-0">
              <b className="font-[640]">{who}</b> <span className="text-muted">{what}.</span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
