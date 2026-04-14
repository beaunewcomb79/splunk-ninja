import { useState, useMemo } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { MiniDashPreview } from '@/components/themes/MiniDashPreview'
import type { ThemeData } from '@/stores/workflowStore'

// ── Props ─────────────────────────────────────────────────────────────────────

interface ThemeCreateFormProps {
  onRun: (commandName: string, args: string) => void
}

// ── Constants ─────────────────────────────────────────────────────────────────

const STYLE_PRESETS = [
  'glassmorphic', 'neumorphic', 'flat', 'aurora',
  'neon', 'corporate', 'terminal', 'organic',
] as const

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Prompt-driven theme creation form.
 * Primary input: description textarea. Optional: seed color hex + style preset pill.
 * MiniDashPreview updates live as the user types a valid seed color (THM-03).
 * Clicking Generate Theme calls onRun with 'dash:studio:theme' and assembled create args.
 *
 * THM-02: structured theme creation form
 * THM-03: live MiniDashPreview updates from seedColor state
 */
export function ThemeCreateForm({ onRun }: ThemeCreateFormProps) {
  const [prompt, setPrompt] = useState('')
  const [seedColor, setSeedColor] = useState('')
  const [selectedStyle, setSelectedStyle] = useState<string | null>(null)

  // ── Live preview derivation (THM-03) ──────────────────────────────────────
  // previewTheme: derived from seedColor — updates instantly as user types
  const previewTheme = useMemo<ThemeData>(() => {
    // Use user-typed hex if valid, otherwise default to a neutral blue
    const base = /^#[0-9a-fA-F]{6}$/.test(seedColor) ? seedColor : '#3b82f6'

    const r = parseInt(base.slice(1, 3), 16)
    const g = parseInt(base.slice(3, 5), 16)
    const b = parseInt(base.slice(5, 7), 16)

    const toHex = (n: number) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0')
    const shift = (rv: number, gv: number, bv: number, amt: number) =>
      `#${toHex(rv + amt)}${toHex(gv + amt)}${toHex(bv + amt)}`

    return {
      name: 'Preview',
      seriesColors: [
        base,
        shift(r, g, b, 30),
        shift(r, g, b, -30),
        shift(r, g, b, 60),
      ],
      status: {
        healthy: '#22c55e',
        warning: '#eab308',
        critical: '#ef4444',
        info: base,
      },
      backgrounds: {
        dashboard: shift(r, g, b, -120),
        panel: `rgba(${r}, ${g}, ${b}, 0.15)`,
        header: shift(r, g, b, -140),
      },
      text: {
        primary: '#f1f5f9',
        secondary: '#94a3b8',
      },
    }
  }, [seedColor])

  // ── Args assembly ─────────────────────────────────────────────────────────

  function buildFinalArgs(): string {
    let result = `create ${prompt.trim()}`
    if (seedColor.trim()) result += ` --hex "${seedColor.trim()}"`
    if (selectedStyle) result += ` --style ${selectedStyle}`
    return result
  }

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-[16px] mt-[24px]">
      {/* Prompt textarea — primary input (THM-02) */}
      <div className="flex flex-col gap-[4px]">
        <Label htmlFor="theme-prompt" className="text-[12px] text-muted-foreground">
          Description
        </Label>
        <Textarea
          id="theme-prompt"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="A moody ocean glass theme with deep blues and frosted panels..."
          className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring min-h-[100px]"
        />
      </div>

      {/* Seed color input — optional (THM-02) */}
      <div className="flex flex-col gap-[4px]">
        <Label htmlFor="theme-seed-color" className="text-[12px] text-muted-foreground">
          Seed Color (optional)
        </Label>
        <div className="flex items-center gap-[8px]">
          <Input
            id="theme-seed-color"
            value={seedColor}
            onChange={(e) => setSeedColor(e.target.value)}
            placeholder="#264653"
            className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring flex-1"
          />
          {/* Color swatch — only shown when valid 6-char hex */}
          {/^#[0-9a-fA-F]{6}$/.test(seedColor) && (
            <div
              style={{ backgroundColor: seedColor }}
              className="w-[32px] h-[32px] rounded-md border border-border flex-shrink-0"
              aria-label={`Color preview: ${seedColor}`}
            />
          )}
        </div>
      </div>

      {/* Style preset pills — optional (THM-02) */}
      <div className="flex flex-col gap-[4px]">
        <Label className="text-[12px] text-muted-foreground">
          Style (optional)
        </Label>
        <div className="flex flex-wrap gap-[6px]">
          {STYLE_PRESETS.map((style) => (
            <button
              key={style}
              type="button"
              onClick={() => setSelectedStyle(selectedStyle === style ? null : style)}
              className={[
                'px-[12px] py-[4px] rounded-full text-[12px] font-medium transition-colors duration-150 border',
                selectedStyle === style
                  ? 'bg-primary text-primary-foreground border-primary'
                  : 'bg-transparent text-muted-foreground border-border hover:text-foreground hover:border-foreground/30',
              ].join(' ')}
            >
              {style}
            </button>
          ))}
        </div>
      </div>

      {/* Live MiniDashPreview — updates as seed color changes (THM-03) */}
      <div className="flex flex-col gap-[4px]">
        <Label className="text-[12px] text-muted-foreground">
          Preview
        </Label>
        <div className="rounded-lg border border-border overflow-hidden">
          <MiniDashPreview theme={previewTheme} />
        </div>
      </div>

      {/* CTA */}
      <Button
        type="button"
        onClick={() => onRun('dash:studio:theme', buildFinalArgs())}
        disabled={prompt.trim() === ''}
        className={[
          'bg-primary text-primary-foreground hover:bg-primary/80',
          'text-[14px] font-semibold',
          'focus-visible:ring-1 focus-visible:ring-ring',
          'disabled:opacity-50 disabled:cursor-not-allowed',
        ].join(' ')}
      >
        Generate Theme
      </Button>
    </div>
  )
}
