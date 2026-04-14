import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { AnimatePresence, motion } from 'framer-motion'
import { defineStepper } from '@stepperize/react'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'
import { StepIndicator } from './StepIndicator'

// ── Step machine ─────────────────────────────────────────────────────────────

const { useStepper, steps: STEPS } = defineStepper(
  { id: 'app', label: 'App' },
  { id: 'theme', label: 'Theme' },
  { id: 'layout', label: 'Layout' },
  { id: 'prompt', label: 'Prompt' },
  { id: 'review', label: 'Review' },
)

// ── Types ────────────────────────────────────────────────────────────────────

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

interface WizardData {
  selectedApp: string | null
  isNewApp: boolean
  selectedTheme: string | null
  selectedLayout: 'grid' | 'absolute'
  prompt: string
}

// ── Helpers ──────────────────────────────────────────────────────────────────

/** Slide animation variants for AnimatePresence step transitions. */
const slideVariants = {
  initial: { opacity: 0, x: 20 },
  animate: { opacity: 1, x: 0 },
  exit:    { opacity: 0, x: -20 },
}

const slideTransition = { duration: 0.18 }

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Wizard shell for dash:studio:create.
 * Renders a 5-step guided wizard: App → Theme → Layout → Prompt → Review.
 * Step state machine is powered by @stepperize/react (defineStepper).
 * All wizard state is local (not in workflowStore — transient pre-run data).
 * Step transitions animate with Framer Motion AnimatePresence slide.
 *
 * WIZ-01: Wizard shell with step machine, local state, AnimatePresence transitions.
 * WIZ-02: StepIndicator with animated active pill via Framer Motion layoutId.
 */
export function CreateWizard({ command, onBack, onRun }: SmartFormProps) {
  const stepper = useStepper()
  const storeApp = useWorkflowStore((s) => s.selectedApp)

  // WIZ-09: selectedLayout defaults to 'absolute'
  const [wizardData, setWizardData] = useState<WizardData>({
    selectedApp: storeApp,       // FRM-22: initialize from sticky store selection
    isNewApp: false,
    selectedTheme: null,
    selectedLayout: 'absolute',  // WIZ-09: default to absolute layout
    prompt: '',
  })

  // ── Derived state ──────────────────────────────────────────────────────────

  const currentIndex = stepper.state.current.index
  const isFirst = stepper.state.isFirst
  const isLast = stepper.state.isLast

  // ── Helpers ────────────────────────────────────────────────────────────────

  function buildFinalArgs(): string {
    let args = wizardData.prompt.trim()
    if (wizardData.selectedApp) args += ` --app ${wizardData.selectedApp}`
    if (wizardData.selectedTheme) args += ` --theme ${wizardData.selectedTheme}`
    if (wizardData.selectedLayout === 'absolute') args += ` --layout absolute`
    return args
  }

  function handleBack() {
    if (isFirst) {
      onBack()
    } else {
      stepper.navigation.prev()
    }
  }

  function handleNext() {
    if (isLast) {
      onRun(command.name, buildFinalArgs())
    } else {
      stepper.navigation.next()
    }
  }

  // ── Step content ───────────────────────────────────────────────────────────

  function renderStepContent() {
    const stepId = stepper.state.current.data.id

    switch (stepId) {
      case 'app':
        return (
          <PlaceholderStep
            label="App selector — Phase 18"
            onNext={() => stepper.navigation.next()}
            showBack={false}
            onBack={handleBack}
          />
        )
      case 'theme':
        return (
          <PlaceholderStep
            label="Theme picker — Phase 18"
            onNext={() => stepper.navigation.next()}
            showBack={true}
            onBack={() => stepper.navigation.prev()}
          />
        )
      case 'layout':
        return (
          <PlaceholderStep
            label="Layout picker — wired in Plan 02"
            onNext={() => stepper.navigation.next()}
            showBack={true}
            onBack={() => stepper.navigation.prev()}
          />
        )
      case 'prompt':
        return (
          <PlaceholderStep
            label="Prompt step — wired in Plan 02"
            onNext={() => stepper.navigation.next()}
            showBack={true}
            onBack={() => stepper.navigation.prev()}
          />
        )
      case 'review':
        return (
          <PlaceholderStep
            label="Review — Phase 19"
            onNext={handleNext}
            showBack={true}
            onBack={() => stepper.navigation.prev()}
            isReview
          />
        )
      default:
        return null
    }
  }

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-[16px]">
      {/* Back button */}
      <button
        type="button"
        onClick={handleBack}
        className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring w-fit"
      >
        <ArrowLeft size={16} aria-hidden="true" />
        Back
      </button>

      {/* Heading + description */}
      <div className="flex flex-col gap-[4px]">
        <h2 className="text-[18px] font-semibold text-foreground">
          {command.slug.charAt(0).toUpperCase() + command.slug.slice(1)}
        </h2>
        <p className="text-[14px] text-muted-foreground">{command.description}</p>
      </div>

      <Separator />

      {/* Step indicator */}
      <StepIndicator
        steps={STEPS}
        currentIndex={currentIndex}
      />

      {/* Animated step content */}
      <AnimatePresence mode="wait">
        <motion.div
          key={stepper.state.current.data.id}
          variants={slideVariants}
          initial="initial"
          animate="animate"
          exit="exit"
          transition={slideTransition}
        >
          {renderStepContent()}
        </motion.div>
      </AnimatePresence>
    </div>
  )
}

// ── PlaceholderStep ──────────────────────────────────────────────────────────

interface PlaceholderStepProps {
  label: string
  onNext: () => void
  showBack: boolean
  onBack: () => void
  isReview?: boolean
}

/**
 * Generic placeholder step rendered for all 5 steps in Plan 01.
 * Displays a dashed border box with descriptive label and navigation buttons.
 * Plan 02 replaces layout and prompt steps with real content.
 */
function PlaceholderStep({ label, onNext, showBack, onBack, isReview = false }: PlaceholderStepProps) {
  return (
    <div className="flex flex-col gap-[16px]">
      {/* Placeholder content area */}
      <div className="border-dashed border border-border rounded-lg p-[32px] flex items-center justify-center">
        <p className="text-muted-foreground text-[14px] text-center">{label}</p>
      </div>

      {/* Navigation buttons */}
      <div className="flex items-center justify-between gap-[8px]">
        {showBack ? (
          <Button
            type="button"
            variant="secondary"
            onClick={onBack}
            className="text-[14px] focus-visible:ring-1 focus-visible:ring-ring"
          >
            Back
          </Button>
        ) : (
          <div />
        )}

        <Button
          type="button"
          onClick={onNext}
          disabled={isReview}
          className={[
            'bg-primary text-primary-foreground hover:bg-primary/80',
            'text-[14px] font-semibold',
            'focus-visible:ring-1 focus-visible:ring-ring',
            'disabled:opacity-50 disabled:cursor-not-allowed',
          ].join(' ')}
        >
          {isReview ? 'Build Dashboard' : 'Next'}
        </Button>
      </div>
    </div>
  )
}
