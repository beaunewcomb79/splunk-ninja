import type { UnderstandingSection } from '@/stores/interviewStore'

interface UnderstandingCardProps {
  understanding: UnderstandingSection
}

const SECTIONS: { key: keyof UnderstandingSection; label: string }[] = [
  { key: 'data_sources', label: 'DATA SOURCES' },
  { key: 'visualizations', label: 'VISUALIZATIONS' },
  { key: 'layout', label: 'LAYOUT' },
  { key: 'filters', label: 'FILTERS' },
]

export function UnderstandingCard({ understanding }: UnderstandingCardProps) {
  return (
    <div className="glass-panel rounded-md p-[16px] flex flex-col gap-[12px]">
      <h4 className="text-[15px] font-semibold text-foreground">Here's what I understand...</h4>

      {SECTIONS.map(({ key, label }, idx) => (
        <div key={key}>
          {idx > 0 && <div className="border-t border-border mb-[12px]" />}
          <p className="text-[12px] font-semibold text-muted-foreground uppercase tracking-wide mb-[6px]">
            {label}
          </p>
          <ul className="list-disc pl-[16px] flex flex-col gap-[2px]">
            {understanding[key].map((item, i) => (
              <li key={i} className="text-[13px] text-foreground">
                {item}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}
