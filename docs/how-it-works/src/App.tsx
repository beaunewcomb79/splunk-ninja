import { asset } from './components/asset'
import { Architecture } from './components/Architecture'
import { Cost } from './components/Cost'
import { Learning } from './components/Learning'
import { Line } from './components/Line'
import { Pipeline } from './components/Pipeline'
import { AgentsStill, ArchitectureStill } from './components/Posters'
import { Stack } from './components/Stack'

const SITE = 'https://www.autometa.tech'
const REPO = 'https://github.com/beaunewcomb79/splunk-ninja'
const LINKS = [['Architecture', '#architecture'], ['Cost', '#cost'], ['Agents', '#agents'], ['Learning', '#learning'], ['Built with', '#stack']]

export function App() {
  const still = new URLSearchParams(location.search).get('still')
  if (still === 'architecture') return <ArchitectureStill />
  if (still === 'agents') return <AgentsStill />
  return (
    <>
      <nav className="sticky top-0 z-10 border-b border-line bg-bg" aria-label="Main">
        <div className="wrap flex h-[76px] items-center justify-between gap-6">
          <a href={SITE} className="am-wordmark text-[22px]">autoMETA<span className="am-dot">.</span></a>
          <div className="flex items-center gap-1">
            <div className="flex max-[900px]:hidden">{LINKS.map(([label, href]) => <a key={href} href={href} className="nav-link">{label}</a>)}</div>
            <a href={`${SITE}/contact`} className="am-btn am-btn-primary ml-4">Book a call</a>
          </div>
        </div>
      </nav>
      <main>
        <header className="pt-16 max-[760px]:pt-10">
          <div className="wrap relative">
            <div className="max-w-[820px]">
              <h1 className="t-1">How Splunk Ninja<br />builds a dashboard</h1>
              <p className="lede mt-7">You say what you want to see. A small team of AI agents finds the data, writes the searches, checks the work and puts the dashboard in Splunk. Here is every stop on the way.</p>
              <div className="mt-9 flex flex-wrap items-center gap-x-8 gap-y-5">
                <a href="#architecture" className="am-btn am-btn-primary am-btn-lg">Follow a request</a>
                <a href={REPO} className="text-link">See the code</a>
              </div>
            </div>
            <img src={asset('shots/ninja.webp')} alt="The Splunk Ninja, holding a throwing star and a laptop showing charts" width="626" height="900" className="absolute right-8 bottom-[-46px] h-[430px] w-auto max-[1100px]:hidden" />
          </div>
          <div className="mt-11"><Line seed={6} /></div>
        </header>
        <Architecture />
        <Cost />
        <Pipeline />
        <Learning />
        <Stack />
        <section className="wrap pt-32 max-[760px]:pt-24" aria-labelledby="closing">
          <div className="grid items-end gap-10 min-[760px]:grid-cols-[1.5fr_auto]">
            <div>
              <h2 id="closing" className="t-1 max-w-[12em]">See it run on your Splunk</h2>
              <p className="lede mt-6">Book a call and we&rsquo;ll walk through it together, starting with a dashboard you actually need.</p>
            </div>
            <a href={`${SITE}/contact`} className="am-btn am-btn-primary am-btn-lg justify-self-start">Book a discovery call</a>
          </div>
        </section>
      </main>
      <footer className="wrap mt-28 pb-14">
        <div className="flex flex-wrap items-baseline justify-between gap-6 border-t border-line pt-10 text-[15px] text-muted">
          <div><p className="am-wordmark text-[22px]">autoMETA<span className="am-dot">.</span></p><p className="mt-2">AI agents and the data under them. Since 2013.</p></div>
          <p className="max-w-[38em] text-[14px] text-faint">Splunk is a trademark of Splunk LLC. Claude is a trademark of Anthropic. Other names and logos belong to their owners. Splunk Ninja is an independent project.</p>
        </div>
      </footer>
    </>
  )
}
