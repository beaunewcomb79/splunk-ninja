import { Lightbulb } from 'lucide-react'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

// ── Types ────────────────────────────────────────────────────────────────────

interface PromptStepProps {
  value: string
  onChange: (prompt: string) => void
  minLength?: number
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Prompt step for the create wizard.
 * Renders a large textarea with placeholder tips and a character count display.
 * Navigation buttons are NOT rendered here — that is handled by CreateWizard.
 *
 * WIZ-10: Large textarea with prompt tips.
 * WIZ-11: 20-char minimum gate (enforced by parent via disabled Next button).
 */
export function PromptStep({ value, onChange, minLength = 20 }: PromptStepProps) {
  const charCount = value.length
  const meetsMinimum = charCount >= minLength

  return (
    <div className="flex flex-col gap-[12px]">
      {/* Label + Textarea */}
      <div className="flex flex-col gap-[6px]">
        <Label
          htmlFor="wizard-prompt"
          className="text-[13px] font-medium text-foreground"
        >
          Dashboard Description
        </Label>
        <Textarea
          id="wizard-prompt"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={
            'Describe the dashboard you want to build. For example:\n\n' +
            'A KPI dashboard for the web tier showing error rates, average response time, ' +
            'and request volume over time. Include a host breakdown table and filters for ' +
            'environment and sourcetype.'
          }
          className={[
            'glass-input border-border text-foreground text-[13px]',
            'placeholder:text-muted-foreground',
            'focus-visible:ring-1 focus-visible:ring-ring',
            'min-h-[160px] resize-y',
          ].join(' ')}
        />

        {/* Character count */}
        <p
          className={[
            'text-[11px] text-right transition-colors duration-150',
            meetsMinimum ? 'text-primary' : 'text-muted-foreground',
          ].join(' ')}
        >
          {charCount} / {minLength} min
        </p>
      </div>

      {/* Tips box */}
      <div className="glass-panel rounded-md p-[12px]">
        <p className="text-[12px] font-medium text-foreground mb-[6px]">
          Tips for a great prompt
        </p>
        <ul className="flex flex-col gap-[6px]">
          {[
            'Mention specific index names and sourcetypes for accurate SPL',
            'Describe the KPIs or metrics you want to track',
            'Specify the time range or update frequency',
            'Include any filtering requirements (host, environment, etc.)',
          ].map((tip) => (
            <li key={tip} className="flex items-start gap-[6px] text-[12px] text-muted-foreground">
              <Lightbulb
                size={12}
                aria-hidden="true"
                className="flex-shrink-0 mt-[2px] text-muted-foreground"
              />
              {tip}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
