import { useRef, useEffect } from 'react'
import type { ThemeData } from '@/stores/workflowStore'
import { ThemeCard } from './ThemeCard'

interface ThemeScrollStripProps {
  themes: ThemeData[]
  selectedIndex: number
  onSelect: (index: number) => void
}

/**
 * Apple-style horizontal scroll strip carousel for browsing dashboard themes.
 * Cards snap to center with CSS scroll-snap. Selected card is full opacity/scale;
 * non-selected cards render at 0.88 scale and 0.5 opacity with smooth CSS transitions.
 * Supports arrow key navigation, prev/next buttons, and pagination dots.
 * Scrollbar is hidden on all browsers via the scrollbar-hide Tailwind utility.
 */
export function ThemeScrollStrip({ themes, selectedIndex, onSelect }: ThemeScrollStripProps) {
  const containerRef = useRef<HTMLDivElement>(null)

  // ── Scroll selected card into center view ───────────────────────────────
  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const card = container.children[selectedIndex] as HTMLElement | undefined
    card?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
  }, [selectedIndex])

  // ── Reset index when theme list changes ─────────────────────────────────
  useEffect(() => {
    if (themes.length > 0 && selectedIndex >= themes.length) {
      onSelect(0)
    }
  }, [themes.length, selectedIndex, onSelect])

  // ── Clamp-safe index advance ────────────────────────────────────────────
  const advance = (delta: number) => {
    const next = Math.max(0, Math.min(themes.length - 1, selectedIndex + delta))
    onSelect(next)
  }

  // ── Keyboard navigation ─────────────────────────────────────────────────
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') {
      e.preventDefault()
      advance(-1)
    } else if (e.key === 'ArrowRight') {
      e.preventDefault()
      advance(1)
    }
  }

  // ── Empty state ─────────────────────────────────────────────────────────
  if (themes.length === 0) {
    return (
      <div
        className="flex flex-col items-center justify-center"
        style={{ minHeight: 420, gap: 8 }}
      >
        <p className="text-foreground" style={{ fontSize: 18, fontWeight: 600 }}>
          No themes available
        </p>
        <p className="text-muted-foreground" style={{ fontSize: 14, textAlign: 'center', maxWidth: 320 }}>
          Could not load themes from the gateway. Check your connection in Settings.
        </p>
      </div>
    )
  }

  return (
    <div
      role="region"
      aria-label="Theme browser"
      aria-roledescription="carousel"
      className="flex flex-col items-center gap-[24px]"
    >
      {/* Row: prev button + scroll container + next button */}
      <div className="flex flex-row items-center gap-[16px] w-full">
        {/* Prev button */}
        <button
          aria-label="Previous theme"
          onClick={() => advance(-1)}
          disabled={selectedIndex === 0}
          style={{
            background: 'none',
            border: '1px solid var(--border)',
            borderRadius: 4,
            padding: '8px 12px',
            color: selectedIndex === 0 ? 'var(--muted-foreground)' : 'var(--foreground)',
            cursor: selectedIndex === 0 ? 'default' : 'pointer',
            fontSize: 16,
            flexShrink: 0,
          }}
        >
          ‹
        </button>

        {/* Scroll container with CSS snap */}
        <div
          ref={containerRef}
          className="flex flex-row overflow-x-auto gap-[16px] px-[16px] scrollbar-hide"
          style={{ scrollSnapType: 'x mandatory', scrollBehavior: 'smooth' }}
          tabIndex={0}
          onKeyDown={handleKeyDown}
        >
          {themes.map((theme, i) => (
            <div
              key={theme.name}
              style={{
                scrollSnapAlign: 'center',
                flexShrink: 0,
                opacity: i === selectedIndex ? 1 : 0.5,
                transform: i === selectedIndex ? 'scale(1)' : 'scale(0.88)',
                transition: 'transform 0.3s ease, opacity 0.3s ease',
                cursor: 'pointer',
              }}
              onClick={() => onSelect(i)}
            >
              <ThemeCard
                theme={theme}
                isCenter={i === selectedIndex}
                isSelected={i === selectedIndex}
                onSelect={() => onSelect(i)}
              />
            </div>
          ))}
        </div>

        {/* Next button */}
        <button
          aria-label="Next theme"
          onClick={() => advance(1)}
          disabled={selectedIndex === themes.length - 1}
          style={{
            background: 'none',
            border: '1px solid var(--border)',
            borderRadius: 4,
            padding: '8px 12px',
            color: selectedIndex === themes.length - 1 ? 'var(--muted-foreground)' : 'var(--foreground)',
            cursor: selectedIndex === themes.length - 1 ? 'default' : 'pointer',
            fontSize: 16,
            flexShrink: 0,
          }}
        >
          ›
        </button>
      </div>

      {/* Pagination dots */}
      <div className="flex flex-row gap-[8px] items-center" role="tablist">
        {themes.map((theme, i) => (
          <button
            key={theme.name}
            role="tab"
            aria-label={`Go to theme ${i + 1}`}
            aria-selected={i === selectedIndex}
            onClick={() => onSelect(i)}
            style={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              border: 'none',
              backgroundColor: i === selectedIndex ? 'var(--primary)' : 'var(--secondary)',
              cursor: 'pointer',
              padding: 0,
              transition: 'background-color 0.2s ease',
            }}
          />
        ))}
      </div>
    </div>
  )
}
