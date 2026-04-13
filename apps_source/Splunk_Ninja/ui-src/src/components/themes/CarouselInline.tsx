import { useState } from 'react'
import { motion } from 'framer-motion'
import { ThemeCarousel } from './ThemeCarousel'
import type { ThemeData } from '@/stores/workflowStore'

interface CarouselInlineProps {
  themes: ThemeData[]
  onSelect: (themeName: string) => void
}

/**
 * Wrapper that renders ThemeCarousel in the PipelineView Q&A slot
 * when a theme-selection question is detected. Slides in with a
 * Framer Motion animation and shows a confirmation message after
 * the user picks a theme.
 */
export function CarouselInline({ themes, onSelect }: CarouselInlineProps) {
  const [selectedThemeName, setSelectedThemeName] = useState<string | null>(null)

  function handleSelect(themeName: string) {
    if (!themeName) {
      // Escape / dismiss — call onSelect with empty string to signal dismissal
      onSelect('')
      return
    }
    setSelectedThemeName(themeName)
    // Brief confirmation display, then submit the answer
    setTimeout(() => {
      onSelect(themeName)
    }, 500)
  }

  return (
    <motion.div
      initial={{ y: -20, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      className="glass-panel rounded-lg p-[24px]"
      // Keyboard: Escape dismisses the carousel
      onKeyDown={(e: React.KeyboardEvent) => {
        if (e.key === 'Escape') {
          handleSelect('')
        }
      }}
      tabIndex={-1}
    >
      {/* Prompt banner */}
      <p className="text-[14px] text-foreground mb-[16px]">
        Choose a theme for your dashboard.
      </p>

      {selectedThemeName ? (
        // Confirmation message after selection
        <p className="text-[14px]" style={{ color: 'var(--color-step-complete)' }}>
          Theme selected. The agent will continue with {selectedThemeName}.
        </p>
      ) : (
        <ThemeCarousel
          themes={themes}
          onSelect={handleSelect}
          selectedTheme={selectedThemeName}
        />
      )}
    </motion.div>
  )
}
