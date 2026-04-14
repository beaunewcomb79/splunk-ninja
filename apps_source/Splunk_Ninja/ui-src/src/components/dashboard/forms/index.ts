import { CreateWizard } from './wizard/CreateWizard'
import { UpdateForm } from './UpdateForm'
import { DeployForm } from './DeployForm'
import { OptimizeForm } from './OptimizeForm'
import { ValidateForm } from './ValidateForm'
import { ThemeForm } from './ThemeForm'
import { ReviewForm } from './ReviewForm'
import { PullForm } from './PullForm'
import { FixForm } from './FixForm'
import { CommandForm } from '../CommandForm'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

type FormComponent = React.ComponentType<{
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}>

// ── Dispatch table ────────────────────────────────────────────────────────────

/**
 * Static map of command name → form component.
 * All 8 dash:studio commands have dedicated smart forms.
 * Unknown commands fall back to the generic CommandForm.
 */
export const COMMAND_FORMS: Record<string, FormComponent> = {
  'dash:studio:create':   CreateWizard,
  'dash:studio:update':   UpdateForm,
  'dash:studio:deploy':   DeployForm,
  'dash:studio:optimize': OptimizeForm,
  'dash:studio:validate': ValidateForm,
  'dash:studio:theme':    ThemeForm,
  'dash:studio:review':   ReviewForm,
  'dash:studio:pull':     PullForm,
  'dash:studio:fix':      FixForm,
}

/**
 * Resolve the form component for a given command name.
 * Returns the command-specific smart form, or the generic CommandForm as fallback
 * for any unknown command slug.
 */
export function getCommandForm(commandName: string): FormComponent {
  return COMMAND_FORMS[commandName] ?? CommandForm
}
