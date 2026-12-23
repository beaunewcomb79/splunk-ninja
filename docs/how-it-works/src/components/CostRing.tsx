/** Circles the Cost column on the builds screenshot (1130 x 474). */
export function CostRing({ on = true, children }: { on?: boolean; children: React.ReactNode }) {
  return (
    <div className="relative">
      {children}
      {on && <span aria-hidden="true" className="absolute rounded-[10px] border-[3px] border-accent" style={{ left: '62.6%', top: '57%', width: '8%', height: '18.4%' }} />}
    </div>
  )
}
