import { useState, useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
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

  // ── Load commands from gateway on mount ────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()
  const { commandsLoaded, setCommands } = useWorkflowStore()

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

  // Suppress unused warning for selectedCommand/setSelectedCommand/pageState/setPageState
  // until Plan 02 wires them to CommandGrid
  void selectedCommand
  void setSelectedCommand
  void pageState
  void setPageState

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
            <div>Command grid placeholder</div>
          </motion.div>
        )}

        {pageState === 'form' && (
          <motion.div
            key="form"
            variants={formVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div>Command form placeholder</div>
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
