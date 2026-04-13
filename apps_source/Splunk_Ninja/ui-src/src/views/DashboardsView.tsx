import { useState, useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { getSplunkUser } from '@/lib/splunk'
import { CommandGrid } from '@/components/dashboard/CommandGrid'
import { CommandForm } from '@/components/dashboard/CommandForm'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Animation variants (per UI-SPEC Fly-Out Animation Contract) ───────────────

const gridVariants = {
  initial: { opacity: 0, scale: 0.92 },
  animate: { opacity: 1, scale: 1, transition: { type: 'spring', stiffness: 350, damping: 25, duration: 0.22 } },
  exit: { opacity: 0, scale: 0.85, y: -12, transition: { duration: 0.2, ease: 'easeIn' } },
}

const formVariants = {
  initial: { opacity: 0, y: 24 },
  animate: { opacity: 1, y: 0, transition: { type: 'spring', stiffness: 400, damping: 28, duration: 0.25 } },
  exit: { opacity: 0, y: 16, transition: { duration: 0.18, ease: 'easeIn' } },
}

const runningVariants = {
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.28, ease: 'easeOut' } },
  exit: { opacity: 0, y: -8, transition: { duration: 0.15, ease: 'easeIn' } },
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DashboardsView() {
  // Page state machine: 'grid' | 'form' | 'running'
  const [pageState, setPageState] = useState<'grid' | 'form' | 'running'>('grid')

  // Selected command managed in LOCAL state (per RESEARCH.md Pitfall 3 — do NOT use workflowStore.selectCommand)
  const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

  // Pre-cache themes so carousel is ready if Theme Builder asks a question
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()
  const { commands, commandsLoaded, setCommands, startSession, failSession, setArguments } = useWorkflowStore()

  // ── Load commands from gateway on mount ────────────────────────────────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected' || commandsLoaded) return

    fetch(`${gatewayUrl}/ui/commands`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return
        return res.json()
      })
      .then((data: CommandMeta[] | undefined) => {
        if (data) setCommands(data)
      })
      .catch(() => {
        // Gateway unreachable — command grid shows empty state
      })
  }, [gatewayUrl, gwStatus, commandsLoaded, authToken, setCommands])

  // ── Run handler — calls gateway /ui/run and transitions to running state ───
  const handleRun = async (commandName: string, args: string) => {
    try {
      setArguments(args)
      const splunkUser = await getSplunkUser()
      const res = await fetch(`${gatewayUrl}/ui/run`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ command: commandName, arguments: args, splunk_user: splunkUser }),
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to start workflow' }))
        failSession((err as { detail?: string }).detail ?? 'Failed to start workflow')
        return
      }
      const data = (await res.json()) as { session_id: string }
      startSession(data.session_id)
      setPageState('running')
    } catch (err) {
      failSession(err instanceof Error ? err.message : 'Network error')
    }
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col gap-[24px]">
      <AnimatePresence mode="wait">
        {pageState === 'grid' && (
          <motion.div
            key="grid"
            variants={gridVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <CommandGrid
              commands={commands}
              onSelect={(cmd) => {
                setSelectedCommand(cmd)
                setPageState('form')
              }}
              disabled={false}
            />
          </motion.div>
        )}

        {pageState === 'form' && selectedCommand && (
          <motion.div
            key="form"
            variants={formVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <CommandForm
              command={selectedCommand}
              onBack={() => {
                setSelectedCommand(null)
                setPageState('grid')
              }}
              onRun={handleRun}
            />
          </motion.div>
        )}

        {pageState === 'running' && (
          <motion.div
            key="running"
            variants={runningVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div>Running state placeholder</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
