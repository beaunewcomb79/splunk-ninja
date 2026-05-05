import { AnimatePresence } from 'framer-motion'
import { Hammer, Wrench, Palette } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { PipelineNode } from './PipelineNode'
import { NodeConnector } from './NodeConnector'
import { ChatBubble } from './ChatBubble'

// ── Agent Icon Map (per UI-SPEC) ─────────────────────────────────────────────

const AGENT_ICONS: Record<string, LucideIcon> = {
  'Builder':       Hammer,
  'Optimizer':     Wrench,
  'Theme Builder': Palette,
}

// Display labels (shorter names for the pipeline nodes)
const DISPLAY_LABELS: Record<string, string> = {
  'Builder':       'Build',
  'Optimizer':     'Optimize',
  'Theme Builder': 'Theme',
}

// Steps hidden from the visual pipeline (still tracked in store for SSE events)
const HIDDEN_STEPS = new Set(['Validator'])

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Pipeline DAG — renders 6 agent nodes in a horizontal row with animated
 * connectors and live ChatBubbles on the currently running node.
 *
 * Reads steps from workflowStore (D-31 — no hardcoded steps).
 * Each PipelineNode is connected to the next by a NodeConnector that
 * activates once the source node reaches 'complete'.
 */
export function PipelineDAG() {
  const steps = useWorkflowStore((s) => s.steps)
  const phase = useWorkflowStore((s) => s.phase)

  // Filter to only visible pipeline nodes
  const visibleSteps = steps.filter((s) => !HIDDEN_STEPS.has(s.name))
  // Validator is hidden but tracked — if it completes, show validation badge
  const validatorStep = steps.find((s) => s.name === 'Validator')
  const validated = validatorStep?.status === 'complete'

  return (
    <section
      role="region"
      aria-label="Dashboard build pipeline"
      className="w-full"
    >
      {/* DAG container — overflow-visible so ChatBubbles render below nodes without clipping */}
      <div
        className="glass-panel w-full rounded-lg p-[16px] overflow-visible"
        style={{
          minHeight: '91px',
          paddingBottom: '52px',
        }}
      >
        {/* Section heading */}
        <h2
          className="text-[18px] font-semibold leading-[1.4] mb-[16px] text-foreground"
        >
          Pipeline
        </h2>

        {/* Node row */}
        <div className="flex flex-row justify-center items-start">
          {(() => {
            // Calculate stagger offsets: if adjacent steps both have bubbles, push later ones down
            const BUBBLE_HEIGHT = 48  // approximate height of a chat bubble
            const activeBubbles = visibleSteps.map((s) =>
              (s.actionText && s.status !== 'idle') || (!s.actionText && s.subagentText && s.status === 'running')
            )
            const offsets = visibleSteps.map((_, i) => {
              // Count consecutive active bubbles before this one
              let offset = 0
              for (let j = Math.max(0, i - 1); j < i; j++) {
                if (activeBubbles[j]) offset += BUBBLE_HEIGHT
              }
              return offset
            })

            return visibleSteps.map((step, index) => {
              const Icon = AGENT_ICONS[step.name] ?? Hammer
              const prevStep = index > 0 ? visibleSteps[index - 1] : null
              const connectorActive = prevStep !== null && prevStep.status === 'complete'
              const label = DISPLAY_LABELS[step.name] ?? step.name
              // Show validation badge on completed nodes when Validator passes
              const showValidated = validated && step.status === 'complete'

              return (
                <div key={step.name} className="flex items-center">
                  {index > 0 && <NodeConnector active={connectorActive} />}

                  <PipelineNode step={step} icon={Icon} label={label} validated={showValidated} bubbleOffsetY={offsets[index]}>
                    <AnimatePresence>
                      {step.actionText && step.status !== 'idle' && (
                        <ChatBubble
                          key={`chatbubble-${step.name}-${step.actionText}`}
                          agentName={step.name}
                          message={step.actionText}
                        />
                      )}
                      {!step.actionText && step.subagentText && step.status === 'running' && (
                        <ChatBubble
                          key={`subagent-${step.name}-${step.subagentText}`}
                          agentName={step.name}
                          message={step.subagentText}
                          variant="subagent"
                          ttl={10000}
                        />
                      )}
                    </AnimatePresence>
                  </PipelineNode>
                </div>
              )
            })
          })()}
        </div>

        {/* Idle state message (per UI-SPEC copywriting) */}
        {phase === 'idle' && (
          <p
            className="text-[14px] leading-[1.5] text-center mt-[12px] text-muted-foreground"
          >
            Select a command and run a workflow to see the pipeline activate.
          </p>
        )}
      </div>
    </section>
  )
}
