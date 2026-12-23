/** One dashboard, drawn at each stage of the pipeline. Stage 0 is the Builder's output, stage 4 is validated. */
const BARS = [[30, 8], [44, 6], [38, 12], [56, 9], [49, 16], [62, 10], [54, 7], [70, 12]]
const TREND = 'M0 46 L26 38 L52 42 L78 26 L104 32 L130 18 L156 24 L182 10'
const PANELS = [105, 166, 320, 474, 535]

export function Preview({ stage }: { stage: number }) {
  const color = stage >= 3
  const tuned = stage >= 2
  const c = (v: string) => (color ? v : 'var(--am-edge)')
  const fade = { transition: 'fill 500ms, stroke 500ms, opacity 500ms' }
  const kpis = [
    { x: 20, name: 'Requests', value: '1.2M', tone: 'var(--am-info)', d: 'M0 14 L31 10 L62 12 L93 5 L124 8 L155 2' },
    { x: 225.5, name: 'Error rate', value: tuned ? '0.8%' : '0.8', tone: 'var(--am-danger)', d: 'M0 4 L31 6 L62 3 L93 10 L124 9 L155 14' },
    { x: 431, name: 'Response time', value: tuned ? '182 ms' : '182', tone: 'var(--am-ok)', d: 'M0 9 L31 5 L62 10 L93 7 L124 11 L155 8' },
  ]
  const searches = stage >= 1 ? [320] : PANELS.map((_, i) => 80 + i * 120)
  return (
    <svg viewBox="0 0 640 520" className="block h-auto w-full" role="img" aria-label={`The dashboard after the ${['Builder', 'Optimizer', 'Viz Tuner', 'Theme Builder', 'Validator'][stage]}`}>
      <rect width="640" height="376" rx="16" fill="#101419" />
      {kpis.map((k) => (
        <g key={k.name} transform={`translate(${k.x} 20)`}>
          <rect width="189" height="104" rx="10" fill="var(--am-surface)" />
          <text x="16" y="28" fontSize="14" fill="var(--am-muted)">{k.name}</text>
          <text x="16" y="66" fontSize="31" fontWeight="680" fill={color ? k.tone : 'var(--am-quiet)'} style={fade}>{k.value}</text>
          <path d={k.d} transform="translate(16 78)" fill="none" strokeWidth="2.4" strokeLinejoin="round" stroke={c(k.tone)} opacity={tuned ? 1 : 0} style={fade} />
        </g>
      ))}
      <g transform="translate(20 140)">
        <rect width="292" height="216" rx="10" fill="var(--am-surface)" />
        <text x="16" y="30" fontSize="14" fill="var(--am-muted)">Response time by hour</text>
        <g opacity={tuned ? 1 : 0} style={fade} fontSize="11.5" fill="var(--am-faint)">
          {['300', '200', '100'].map((t, i) => <g key={t}><text x="16" y={64 + i * 42}>{t}</text><path d={`M44 ${60 + i * 42}H276`} stroke="var(--am-line)" strokeWidth="1.5" /></g>)}
          <text x="46" y="200">8 am</text><text x="150" y="200">noon</text><text x="246" y="200">4 pm</text>
        </g>
        <path d={TREND} transform="translate(50 62) scale(1.2 1.9)" fill="none" vectorEffect="non-scaling-stroke" strokeWidth="3" strokeLinejoin="round" stroke={c('var(--am-info)')} style={fade} />
      </g>
      <g transform="translate(328 140)">
        <rect width="292" height="216" rx="10" fill="var(--am-surface)" />
        <text x="16" y="30" fontSize="14" fill="var(--am-muted)">Requests by status</text>
        {BARS.map(([ok, bad], i) => (
          <g key={i} transform={`translate(${20 + i * 32} 0)`}>
            <rect width={tuned ? 20 : 11} x="0" y={176 - ok * 1.5} height={ok * 1.5} fill={c('var(--am-ok)')} style={{ ...fade, transition: 'all 500ms' }} />
            <rect width={tuned ? 20 : 9} x={tuned ? 0 : 12} y={tuned ? 176 - ok * 1.5 - bad * 1.5 - 2 : 176 - bad * 1.5} height={bad * 1.5} fill={color ? 'var(--am-danger)' : 'var(--am-quiet)'} style={{ transition: 'all 500ms' }} />
          </g>
        ))}
        <g opacity={tuned ? 1 : 0} style={fade} fontSize="12.5" fill="var(--am-muted)">
          <rect x="20" y="191" width="10" height="10" fill={c('var(--am-ok)')} style={fade} /><text x="36" y="201">Success</text>
          <rect x="110" y="191" width="10" height="10" fill={color ? 'var(--am-danger)' : 'var(--am-quiet)'} style={fade} /><text x="126" y="201">Error</text>
        </g>
      </g>
      <g opacity={stage >= 4 ? 1 : 0} style={fade}>
        {[[193, 36], [398.5, 36], [604, 36], [296, 156], [604, 156]].map(([x, y], i) => (
          <g key={i} transform={`translate(${x} ${y})`}>
            <circle r="12" fill="var(--am-ok)" /><path d="m-5 0 3.500 3.500 6.500-7" fill="none" stroke="var(--am-bg)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        ))}
      </g>
      {/* the searches underneath */}
      <g fill="none" strokeWidth="2">
        {PANELS.map((x, i) => {
          const from = stage >= 1 ? 320 : searches[i]
          return <path key={i} d={`M${from} 462 C${from} 420 ${x} 424 ${x} 380`} stroke={stage >= 1 ? 'var(--am-accent)' : 'var(--am-edge)'} />
        })}
      </g>
      {searches.map((x, i) => (
        <g key={`${stage >= 1}-${i}`}>
          <rect x={x - (stage >= 1 ? 118 : 52)} y="462" width={stage >= 1 ? 236 : 104} height="40" rx="10" fill="var(--am-surface)" />
          <text x={x} y="487" textAnchor="middle" fontSize="14.5" fontWeight="600" fill="var(--am-text)">{stage >= 1 ? 'One shared base search' : `Search ${'ABCDE'[i]}`}</text>
        </g>
      ))}
    </svg>
  )
}
