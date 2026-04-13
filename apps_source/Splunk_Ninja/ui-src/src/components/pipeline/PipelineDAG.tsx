import { AnimatePresence } from 'framer-motion'
import { Hammer, Wrench, SlidersHorizontal, Palette, ShieldCheck, Rocket } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { PipelineNode } from './PipelineNode'
import { NodeConnector } from './NodeConnector'
import { InfoBubble } from './InfoBubble'

// ── Agent Icon Map (per UI-SPEC) ─────────────────────────────────────────────

const AGENT_ICONS: Record<string, LucideIcon> = {
  'Builder':       Hammer,
  'Optimizer':     Wrench,
  'Viz Tuner':     SlidersHorizontal,
  'Theme Builder': Palette,
  'Validator':     ShieldCheck,
  'Deploy':        Rocket,
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Pipeline DAG — renders 6 agent nodes in a horizontal row with animated
 * connectors and live InfoBubbles on the currently running node.
 *
 * Reads steps from workflowStore (D-31 — no hardcoded steps).
 * Each PipelineNode is connected to the next by a NodeConnector that
 * activates once the source node reaches 'complete'.
 */
export function PipelineDAG() {
  const steps = useWorkflowStore((s) => s.steps)
  const phase = useWorkflowStore((s) => s.phase)

  return (
    <section
      role="region"
      aria-label="Dashboard build pipeline"
      className="w-full"
    >
      {/* DAG container */}
      <div
        className="w-full rounded-lg p-[24px]"
        style={{
          minHeight: '140px',
          backgroundColor: '#141A1E',
          border: '1px solid #2E373E',
        }}
      >
        {/* Section heading */}
        <h2
          className="text-[18px] font-semibold leading-[1.4] mb-[16px]"
          style={{ color: '#E8EEF2' }}
        >
          Pipeline
        </h2>

        {/* Node row */}
        <div className="flex flex-row justify-center items-center">
          {steps.map((step, index) => {
            const Icon = AGENT_ICONS[step.name] ?? Hammer
            const isRunning = step.status === 'running'
            const prevStep = index > 0 ? steps[index - 1] : null
            const connectorActive = prevStep !== null && prevStep.status === 'complete'

            return (
              <div key={step.name} className="flex items-center">
                {/* Connector between previous and current node */}
                {index > 0 && <NodeConnector active={connectorActive} />}

                {/* Node with optional InfoBubble for running state */}
                <PipelineNode step={step} icon={Icon}>
                  <AnimatePresence>
                    {isRunning && step.actionText && (
                      <InfoBubble
                        key={`infobubble-${step.name}`}
                        actionText={step.actionText}
                        startedAt={step.runningStartedAt ?? null}
                      />
                    )}
                  </AnimatePresence>
                </PipelineNode>
              </div>
            )
          })}
        </div>

        {/* Idle state message (per UI-SPEC copywriting) */}
        {phase === 'idle' && (
          <p
            className="text-[14px] leading-[1.5] text-center mt-[12px]"
            style={{ color: '#8A9BA8' }}
          >
            Select a command and run a workflow to see the pipeline activate.
          </p>
        )}
      </div>
    </section>
  )
}
