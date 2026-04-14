import { motion } from 'framer-motion'
import {
  Check,
  FolderOpen,
  Palette,
  LayoutDashboard,
  MessageSquareText,
  ClipboardCheck,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

// ── Step icon map ───────────────────────────────────────────────────────────

const STEP_ICONS: Record<string, LucideIcon> = {
  app:    FolderOpen,
  theme:  Palette,
  layout: LayoutDashboard,
  prompt: MessageSquareText,
  review: ClipboardCheck,
}

// ── Types ────────────────────────────────────────────────────────────────────

interface StepIndicatorProps {
  steps: readonly { id: string; label: string }[]
  currentIndex: number
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Horizontal icon-based step indicator with animated active pill.
 * Uses Lucide icons per step (matching the pipeline DAG icon style)
 * and Framer Motion layoutId for the animated active highlight.
 *
 * - Completed steps: checkmark icon with primary tint
 * - Active step: icon with animated pill background
 * - Future steps: icon, dimmed
 * - Connecting lines colored for completed segments
 */
export function StepIndicator({ steps, currentIndex }: StepIndicatorProps) {
  return (
    <div className="flex items-center w-full gap-0" role="list" aria-label="Wizard steps">
      {steps.map((step, index) => {
        const isCompleted = index < currentIndex
        const isActive = index === currentIndex
        const isLast = index === steps.length - 1
        const Icon = STEP_ICONS[step.id] ?? ClipboardCheck

        return (
          <div key={step.id} className="flex items-center flex-1 last:flex-none" role="listitem">
            {/* Step circle + label */}
            <div className="flex flex-col items-center gap-[4px]">
              {/* Circle with icon */}
              <div className="relative w-[36px] h-[36px] flex items-center justify-center">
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
                    'relative z-10 flex items-center justify-center w-[36px] h-[36px] rounded-full transition-colors duration-200',
                    isCompleted
                      ? 'bg-primary/20 text-primary'
                      : isActive
                        ? 'text-primary-foreground'
                        : 'border border-border text-muted-foreground',
                  ].join(' ')}
                >
                  {isCompleted ? (
                    <Check size={16} aria-label="Completed" />
                  ) : (
                    <Icon size={16} aria-hidden="true" />
                  )}
                </span>
              </div>
              {/* Step label */}
              <span
                className={[
                  'text-[11px] whitespace-nowrap',
                  isActive
                    ? 'text-foreground font-medium'
                    : 'text-muted-foreground',
                ].join(' ')}
              >
                {step.label}
              </span>
            </div>

            {/* Connecting line */}
            {!isLast && (
              <div className="flex-1 mx-[8px] mt-[-16px]">
                <div
                  className={[
                    'h-[2px] w-full transition-colors duration-300 rounded-full',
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
