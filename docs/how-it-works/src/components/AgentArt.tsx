import { useId } from 'react'

/** Illustrated icons for the agents: matte charcoal objects, off-white inlay, one orange part. Drawn on a 120 grid. */
const INK = '#f1eee8'
const HOT = '#f5803e'

const ART: Record<string, (id: string) => React.ReactNode> = {
  // panels being set into a dashboard; the orange one is on its way in
  Builder: (id) => (
    <>
      <g filter={`url(#${id}s)`}>
        <rect x="10" y="58" width="46" height="46" rx="9" fill={`url(#${id}b)`} />
        <rect x="64" y="58" width="46" height="46" rx="9" fill={`url(#${id}b)`} />
        <rect x="10" y="6" width="46" height="46" rx="9" fill={`url(#${id}b)`} />
      </g>
      <rect x="65" y="13" width="38" height="38" rx="8" fill="none" stroke={INK} strokeOpacity=".45" strokeWidth="2.5" strokeDasharray="5 5" />
      <path d="M20 92V82M29 92V72M38 92V78M47 92V68" stroke={INK} strokeWidth="5" strokeLinecap="round" />
      <path d="m73 90 9-10 8 5 11-15" fill="none" stroke={INK} strokeWidth="4.500" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M20 24h26M20 35h15" stroke={INK} strokeWidth="5" strokeLinecap="round" />
      <g transform="rotate(12 92 24)" filter={`url(#${id}s)`}>
        <rect x="71" y="2" width="42" height="42" rx="9" fill={`url(#${id}h)`} />
        <circle cx="92" cy="23" r="10.500" fill="none" stroke={INK} strokeWidth="5.500" />
        <path d="M92 12.500a10.500 10.500 0 0 1 10.500 10.500" fill="none" stroke="#8c3f14" strokeWidth="5.500" />
      </g>
    </>
  ),
  // many searches go in, one comes out
  Optimizer: (id) => (
    <>
      <path d="M14 20C40 20 34 60 58 60M14 60h44M14 100C40 100 34 60 58 60" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" />
      <path d="M78 60h30" stroke={HOT} strokeWidth="9" strokeLinecap="round" />
      <g filter={`url(#${id}s)`}>
        <circle cx="14" cy="20" r="9" fill={INK} /><circle cx="14" cy="60" r="9" fill={INK} /><circle cx="14" cy="100" r="9" fill={INK} />
        <circle cx="64" cy="60" r="29" fill={`url(#${id}b)`} />
        <circle cx="107" cy="60" r="10.500" fill={`url(#${id}h)`} />
      </g>
      <path d="M47.500 69A19 19 0 1 1 80.500 69" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
      <path d="m64 62 10-11" stroke={HOT} strokeWidth="5.500" strokeLinecap="round" /><circle cx="64" cy="62" r="4.500" fill={HOT} />
    </>
  ),
  // a mixing desk with a chart for a screen
  'Viz Tuner': (id) => (
    <>
      <rect x="8" y="8" width="104" height="104" rx="18" fill={`url(#${id}b)`} filter={`url(#${id}s)`} />
      <rect x="19" y="19" width="82" height="34" rx="8" fill="#15181c" />
      <path d="m26 44 14-9 12 5 14-13 13 7 15-10" fill="none" stroke={HOT} strokeWidth="4.500" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M32 64v36M60 64v36M88 64v36" stroke="#15181c" strokeWidth="7" strokeLinecap="round" />
      <g filter={`url(#${id}s)`}>
        <rect x="21" y="80" width="22" height="12" rx="5" fill={INK} /><rect x="49" y="66" width="22" height="12" rx="5" fill={`url(#${id}h)`} /><rect x="77" y="85" width="22" height="12" rx="5" fill={INK} />
      </g>
    </>
  ),
  // a palette where the colors mean something
  'Theme Builder': (id) => (
    <>
      <path d="M58 10C29 10 7 31 7 60s22 50 48 50c9 0 13-5 13-11 0-7-5-9-5-15 0-6 5-9 11-9h13c14 0 24-9 24-23C111 27 87 10 58 10Z" fill={`url(#${id}b)`} filter={`url(#${id}s)`} />
      <circle cx="33" cy="47" r="10" fill="#f2806c" /><circle cx="56" cy="30" r="10" fill="#e9b04f" /><circle cx="83" cy="38" r="10" fill="#7fc795" /><circle cx="31" cy="76" r="10" fill="#7fb2dc" />
      <g transform="rotate(40 88 86)" filter={`url(#${id}s)`}>
        <rect x="83" y="66" width="11" height="48" rx="5.500" fill={INK} /><rect x="82" y="57" width="13" height="13" rx="3" fill="#a9adb2" />
        <path d="M82 58c0-12 6.500-14 6.500-23 0 9 6.500 11 6.500 23Z" fill={`url(#${id}h)`} />
      </g>
    </>
  ),
  // nothing gets past without a tick
  Validator: (id) => (
    <>
      <path d="M60 6c14 10 29 14 44 14 2 0 3 1 3 3v33c0 30-19 48-47 58C32 104 13 86 13 56V23c0-2 1-3 3-3 15 0 30-4 44-14Z" fill={`url(#${id}b)`} filter={`url(#${id}s)`} />
      <path d="M60 19c11 7 22 11 34 12v25c0 22-13 36-34 44-21-8-34-22-34-44V31c12-1 23-5 34-12Z" fill="none" stroke={INK} strokeWidth="4.500" strokeLinejoin="round" />
      <path d="m43 59 12 13 23-26" fill="none" stroke={HOT} strokeWidth="9.500" strokeLinecap="round" strokeLinejoin="round" />
    </>
  ),
}

export function AgentArt({ name, size = 92 }: { name: string; size?: number }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, '')
  return (
    <svg viewBox="-4 -4 128 128" width={size} height={size} aria-hidden="true" className="shrink-0">
      <defs>
        <linearGradient id={`${id}b`} x1="0" y1="0" x2=".6" y2="1"><stop offset="0" stopColor="#50565e" /><stop offset="1" stopColor="#2c3036" /></linearGradient>
        <linearGradient id={`${id}h`} x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stopColor="#ff9a5c" /><stop offset="1" stopColor="#e56a26" /></linearGradient>
        <filter id={`${id}s`} x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="2.500" stdDeviation="2.200" floodColor="#05080c" floodOpacity=".6" /></filter>
      </defs>
      {ART[name]?.(id)}
    </svg>
  )
}
