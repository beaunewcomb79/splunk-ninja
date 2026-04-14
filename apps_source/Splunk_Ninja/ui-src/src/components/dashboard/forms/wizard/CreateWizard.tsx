import { useState, type ReactNode } from 'react'
import { ArrowLeft } from 'lucide-react'
import { AnimatePresence, motion } from 'framer-motion'
import { defineStepper } from '@stepperize/react'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'
import { StepIndicator } from './StepIndicator'
import { AppCombobox } from './AppCombobox'
import { ThemePicker } from './ThemePicker'
import { LayoutPicker } from './LayoutPicker'
import { PromptStep } from './PromptStep'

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
  const appList = useWorkflowStore((s) => s.appList)
  const themeList = useWorkflowStore((s) => s.themeList)
  const setSelectedApp = useWorkflowStore((s) => s.setSelectedApp)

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
  const stepId = stepper.state.current.data.id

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
    switch (stepId) {
      case 'app':
        return (
          <StepShell
            showBack={false}
            onBack={handleBack}
            onNext={() => stepper.navigation.next()}
            nextDisabled={false}
          >
            <AppCombobox
              apps={appList}
              value={wizardData.selectedApp}
              onChange={(app, isNew) => {
                setWizardData(prev => ({ ...prev, selectedApp: app, isNewApp: isNew }))
                setSelectedApp(app)
              }}
            />
          </StepShell>
        )
      case 'theme':
        return (
          <StepShell
            showBack={true}
            onBack={() => stepper.navigation.prev()}
            onNext={() => stepper.navigation.next()}
            nextDisabled={false}
          >
            <ThemePicker
              themes={themeList}
              value={wizardData.selectedTheme}
              onChange={(themeName) => setWizardData(prev => ({ ...prev, selectedTheme: themeName }))}
            />
          </StepShell>
        )
      case 'layout':
        return (
          <StepShell
            showBack={true}
            onBack={() => stepper.navigation.prev()}
            onNext={() => stepper.navigation.next()}
            nextDisabled={false}
          >
            <LayoutPicker
              value={wizardData.selectedLayout}
              onChange={(layout) => setWizardData(prev => ({ ...prev, selectedLayout: layout }))}
            />
          </StepShell>
        )
      case 'prompt':
        return (
          <StepShell
            showBack={true}
            onBack={() => stepper.navigation.prev()}
            onNext={() => stepper.navigation.next()}
            nextDisabled={wizardData.prompt.trim().length < 20}
          >
            <PromptStep
              value={wizardData.prompt}
              onChange={(prompt) => setWizardData(prev => ({ ...prev, prompt }))}
            />
          </StepShell>
        )
      case 'review':
        // Replaced by ReviewStep in Plan 02
        return (
          <PlaceholderStep
            label="Review & Build — loading..."
            showBack={true}
            onBack={() => stepper.navigation.prev()}
            onNext={handleNext}
            nextDisabled={wizardData.prompt.trim().length < 20}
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

// ── StepShell ────────────────────────────────────────────────────────────────

interface StepShellProps {
  children: ReactNode
  showBack: boolean
  onBack: () => void
  onNext: () => void
  nextDisabled: boolean
  isReview?: boolean
}

/**
 * Navigation shell wrapping real step content (Layout, Prompt).
 * Provides Back + Next/Build buttons without a placeholder box.
 */
function StepShell({ children, showBack, onBack, onNext, nextDisabled, isReview = false }: StepShellProps) {
  return (
    <div className="flex flex-col gap-[16px]">
      {children}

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
          disabled={nextDisabled}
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

// ── PlaceholderStep ──────────────────────────────────────────────────────────

interface PlaceholderStepProps {
  label: string
  onNext: () => void
  showBack: boolean
  onBack: () => void
  nextDisabled?: boolean
  isReview?: boolean
}

/**
 * Generic placeholder step for App (Phase 18), Theme (Phase 18), and Review (Phase 19).
 * Displays a dashed border box with descriptive label and navigation buttons.
 */
function PlaceholderStep({ label, onNext, showBack, onBack, nextDisabled = false, isReview = false }: PlaceholderStepProps) {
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
          disabled={nextDisabled}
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
