import { useRef, useState, useCallback, useEffect } from 'react'
import type { ThemeData } from '@/stores/workflowStore'
import { ThemeCard } from './ThemeCard'

interface ThemeCarouselProps {
  themes: ThemeData[]
  onSelect?: (themeName: string) => void
  selectedTheme?: string | null
}

/**
 * 3D CSS perspective carousel for browsing dashboard themes.
 * Center card is fully opaque; side cards at 60% opacity rotated 35 degrees.
 * Supports drag/swipe (60px threshold), arrow key navigation, prev/next buttons,
 * and clickable pagination dots.
 */
export function ThemeCarousel({ themes, onSelect, selectedTheme }: ThemeCarouselProps) {
  const [selectedIndex, setSelectedIndex] = useState(0)
  const dragStartX = useRef<number | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  // Clamp-safe index advance
  const advance = useCallback(
    (delta: number) => {
      setSelectedIndex((prev) =>
        Math.max(0, Math.min(themes.length - 1, prev + delta))
      )
    },
    [themes.length]
  )

  // Reset index when theme list changes (e.g., first load)
  useEffect(() => {
    setSelectedIndex(0)
  }, [themes.length])

  // ── Drag / pointer capture ──────────────────────────────────────────────
  const handlePointerDown = (e: React.PointerEvent) => {
    dragStartX.current = e.clientX
    e.currentTarget.setPointerCapture(e.pointerId)
  }

  const handlePointerUp = (e: React.PointerEvent) => {
    if (dragStartX.current === null) return
    const delta = e.clientX - dragStartX.current
    if (delta < -60) advance(1)
    else if (delta > 60) advance(-1)
    dragStartX.current = null
  }

  // ── Keyboard navigation ─────────────────────────────────────────────────
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') {
      e.preventDefault()
      advance(-1)
    } else if (e.key === 'ArrowRight') {
      e.preventDefault()
      advance(1)
    } else if ((e.key === 'Enter' || e.key === ' ') && themes[selectedIndex]) {
      e.preventDefault()
      onSelect?.(themes[selectedIndex].name)
    }
  }

  // ── 3D card transform (per UI-SPEC: 800px perspective, 35deg, 60px) ────
  const getCardStyle = (offset: number): React.CSSProperties => ({
    transform: `rotateY(${offset * 35}deg) translateZ(${Math.abs(offset) * -60}px)`,
    opacity: offset === 0 ? 1 : Math.abs(offset) === 1 ? 0.6 : 0,
    pointerEvents: Math.abs(offset) <= 1 ? 'auto' : 'none',
    transition: 'transform 0.35s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.35s ease',
    zIndex: 10 - Math.abs(offset),
    position: 'absolute' as const,
  })

  // ── Empty state ─────────────────────────────────────────────────────────
  if (themes.length === 0) {
    return (
      <div
        className="flex flex-col items-center justify-center"
        style={{ minHeight: 320, gap: 8 }}
      >
        <p className="text-foreground" style={{ fontSize: 18, fontWeight: 600 }}>
          No themes available
        </p>
        <p className="text-muted-foreground" style={{ fontSize: 14, textAlign: 'center', maxWidth: 320 }}>
          Could not load themes from the gateway. Check your connection.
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
      {/* Carousel track with prev/next buttons */}
      <div className="flex flex-row items-center gap-[16px] w-full">
        {/* Prev button */}
        <button
          type="button"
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

        {/* 3D carousel viewport — overflow hidden here, NOT on preserve-3d container */}
        <div
          style={{ flex: 1, overflow: 'hidden', perspective: '800px' }}
        >
          {/* preserve-3d container — NO overflow hidden here (Pitfall 2) */}
          <div
            ref={containerRef}
            style={{
              transformStyle: 'preserve-3d',
              position: 'relative',
              height: 280,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
            tabIndex={0}
            onPointerDown={handlePointerDown}
            onPointerUp={handlePointerUp}
            onKeyDown={handleKeyDown}
          >
            {themes.map((theme, i) => {
              const offset = i - selectedIndex
              // Only render center and ±1 (and ±2 for transition out)
              if (Math.abs(offset) > 2) return null

              return (
                <div
                  key={theme.name}
                  style={getCardStyle(offset)}
                  onClick={() => {
                    if (offset !== 0) advance(offset > 0 ? 1 : -1)
                  }}
                >
                  <ThemeCard
                    theme={theme}
                    isCenter={offset === 0}
                    isSelected={selectedTheme === theme.name}
                    onSelect={(name) => onSelect?.(name)}
                  />
                </div>
              )
            })}
          </div>
        </div>

        {/* Next button */}
        <button
          type="button"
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
            type="button"
            role="tab"
            aria-label={`Go to theme ${i + 1}`}
            aria-selected={i === selectedIndex}
            onClick={() => setSelectedIndex(i)}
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
