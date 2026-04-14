import { motion } from 'framer-motion'
import { Check } from 'lucide-react'

// ── Types ────────────────────────────────────────────────────────────────────

interface StepIndicatorProps {
  steps: readonly { id: string; label: string }[]
  currentIndex: number
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Horizontal numbered step indicator with animated active pill.
 * Uses Framer Motion layoutId to animate the active step highlight sliding
 * between steps as the user navigates forward/back.
 *
 * StepIndicator shows:
 * - Completed steps (index < currentIndex): checkmark icon
 * - Active step: number with layoutId animated pill
 * - Future steps: number, dimmed
 * - Connecting lines colored bg-primary for completed segments
 */
export function StepIndicator({ steps, currentIndex }: StepIndicatorProps) {
  return (
    <div className="flex items-center w-full gap-0" role="list" aria-label="Wizard steps">
      {steps.map((step, index) => {
        const isCompleted = index < currentIndex
        const isActive = index === currentIndex
        const isLast = index === steps.length - 1

        return (
          <div key={step.id} className="flex items-center flex-1 last:flex-none" role="listitem">
            {/* Step circle + label */}
            <div className="flex flex-col items-center gap-[4px]">
              {/* Circle with optional layoutId pill */}
              <div className="relative w-[28px] h-[28px] flex items-center justify-center">
                {isActive && (
                  <motion.span
                    layoutId="wizard-active-step"
                    className="absolute inset-0 rounded-full bg-primary"
                    transition={{ type: 'spring', stiffness: 500, damping: 35 }}
                    aria-hidden="true"
                  />
                )}
                <span
                  className={[
                    'relative z-10 flex items-center justify-center w-[28px] h-[28px] rounded-full text-[12px] font-semibold transition-colors duration-200',
                    isCompleted
                      ? 'bg-primary/20 text-primary'
                      : isActive
                        ? 'text-primary-foreground'
                        : 'border border-border text-muted-foreground',
                  ].join(' ')}
                >
                  {isCompleted ? (
                    <Check size={14} aria-label="Completed" />
                  ) : (
                    <span>{index + 1}</span>
                  )}
                </span>
              </div>
              {/* Step label */}
              <span
                className={[
                  'text-[11px] whitespace-nowrap',
                  isActive
                    ? 'text-foreground font-medium'
                    : isCompleted
                      ? 'text-muted-foreground'
                      : 'text-muted-foreground',
                ].join(' ')}
              >
                {step.label}
              </span>
            </div>

            {/* Connecting line — not rendered after last step */}
            {!isLast && (
              <div className="flex-1 mx-[6px] mt-[-16px]">
                <div
                  className={[
                    'h-[1px] w-full transition-colors duration-300',
                    index < currentIndex ? 'bg-primary' : 'bg-border',
                  ].join(' ')}
                  aria-hidden="true"
                />
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
