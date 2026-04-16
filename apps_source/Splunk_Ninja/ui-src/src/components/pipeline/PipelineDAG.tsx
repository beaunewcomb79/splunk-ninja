import { AnimatePresence } from 'framer-motion'
import { Hammer, Wrench, SlidersHorizontal, Palette, ShieldCheck, Rocket } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { PipelineNode } from './PipelineNode'
import { NodeConnector } from './NodeConnector'
import { ChatBubble } from './ChatBubble'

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
 * connectors and live ChatBubbles on the currently running node.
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
      {/* DAG container — overflow-visible so ChatBubbles render below nodes without clipping */}
      <div
        className="glass-panel w-full rounded-lg p-[24px] overflow-visible"
        style={{
          minHeight: '140px',
          paddingBottom: '80px',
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
            const activeBubbles = steps.map((s) =>
              (s.actionText && s.status !== 'idle') || (!s.actionText && s.subagentText && s.status === 'running')
            )
            const offsets = steps.map((_, i) => {
              // Count consecutive active bubbles before this one
              let offset = 0
              for (let j = Math.max(0, i - 1); j < i; j++) {
                if (activeBubbles[j]) offset += BUBBLE_HEIGHT
              }
              return offset
            })

            return steps.map((step, index) => {
              const Icon = AGENT_ICONS[step.name] ?? Hammer
              const prevStep = index > 0 ? steps[index - 1] : null
              const connectorActive = prevStep !== null && prevStep.status === 'complete'

              return (
                <div key={step.name} className="flex items-center">
                  {index > 0 && <NodeConnector active={connectorActive} />}

                  <PipelineNode step={step} icon={Icon} bubbleOffsetY={offsets[index]}>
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
