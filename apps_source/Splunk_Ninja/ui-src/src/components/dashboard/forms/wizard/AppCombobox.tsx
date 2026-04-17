import { useState } from 'react'
import { Combobox } from '@base-ui/react/combobox'
import { X, ChevronDown, FolderPlus } from 'lucide-react'
import { cn } from '@/lib/utils'

// ── Validation ────────────────────────────────────────────────────────────────

/**
 * Friendly project name validation — allows spaces, caps, numbers, hyphens, underscores.
 * Guards against shell injection and overly long names, but not restrictive.
 */
const PROJECT_NAME_REGEX = /^[A-Za-z0-9 _-]{1,64}$/

function validateProjectName(name: string): string | null {
  if (!name.trim()) return 'Project name cannot be empty'
  if (name.length > 64) return 'Project name must be 64 characters or less'
  if (!PROJECT_NAME_REGEX.test(name)) return 'Project names can contain letters, numbers, spaces, hyphens, and underscores'
  return null
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface AppComboboxProps {
  apps: string[]
  value: string | null
  onChange: (app: string | null, isNew: boolean) => void
}

// ── New App Dialog ────────────────────────────────────────────────────────────

interface NewAppDialogProps {
  open: boolean
  onClose: () => void
  onCreate: (name: string) => void
}

function NewAppDialog({ open, onClose, onCreate }: NewAppDialogProps) {
  const [name, setName] = useState('')
  const error = name.trim() ? validateProjectName(name.trim()) : null

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60" onClick={onClose} />

      {/* Dialog */}
      <div className="glass-modal relative rounded-xl p-[24px] w-[480px] max-w-[90vw] flex flex-col gap-[16px]">
        <div className="flex items-center gap-[8px]">
          <FolderPlus size={20} className="text-primary shrink-0" />
          <h3 className="text-[18px] font-semibold text-foreground">Create New Project</h3>
        </div>

        <p className="text-[14px] text-muted-foreground leading-[1.5]">
          Ninja projects are different than Splunk Apps. They contain:
        </p>

        <ul className="text-[14px] text-foreground leading-[1.6] list-disc pl-[20px] space-y-[4px]">
          <li><strong>Dashboards</strong> — Dashboard Studio JSON files built by agents</li>
          <li><strong>Themes</strong> — Color theme configurations applied to dashboards</li>
          <li><strong>Plans</strong> — Build plans and specifications for each dashboard</li>
          <li><strong>Lookups</strong> — CSV lookup files for dropdown population</li>
          <li><strong>Test artifacts</strong> — Design reviews and validation outputs</li>
        </ul>

        <div className="flex flex-col gap-[8px] mt-[8px]">
          <label className="text-[14px] font-semibold text-foreground">Project Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="My Dashboard Project"
            autoFocus
            className={cn(
              'w-full rounded-lg border px-[12px] py-[8px] text-[14px] text-foreground',
              'glass-input border-border placeholder:text-muted-foreground',
              'outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50',
              error && 'border-destructive focus-visible:border-destructive focus-visible:ring-destructive/30'
            )}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && name.trim() && !error) {
                onCreate(name.trim())
              }
            }}
          />
          {error && (
            <p className="text-[12px] text-destructive" role="alert">{error}</p>
          )}
        </div>

        <div className="flex justify-end gap-[8px] mt-[8px]">
          <button
            type="button"
            onClick={onClose}
            className="px-[16px] py-[8px] text-[14px] rounded-lg text-muted-foreground hover:text-foreground transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => { if (name.trim() && !error) onCreate(name.trim()) }}
            disabled={!name.trim() || !!error}
            className="px-[16px] py-[8px] text-[14px] rounded-lg bg-primary text-primary-foreground font-semibold hover:bg-primary/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Create Project
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Controlled combobox for project selection with "New Project..." dialog.
 * Uses @base-ui/react Combobox primitives for accessible keyboard navigation.
 *
 * - Filters existing projects by typed input (case-insensitive)
 * - "New Project..." option at the bottom opens a creation dialog
 * - Dialog explains what Ninja projects contain and accepts a friendly name
 * - Project names allow spaces, caps, numbers, hyphens, underscores (max 64 chars)
 */
export function AppCombobox({ apps, value, onChange }: AppComboboxProps) {
  const [inputValue, setInputValue] = useState(value ?? '')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [comboOpen, setComboOpen] = useState(false)

  const trimmed = inputValue.trim()

  // Filter existing apps by typed input
  const filteredApps = apps.filter((app) =>
    app.toLowerCase().includes(trimmed.toLowerCase())
  )

  function handleValueChange(newValue: string | null) {
    if (newValue === '__new_app__') {
      setComboOpen(false)
      setDialogOpen(true)
      return
    }
    if (!newValue) {
      onChange(null, false)
      setInputValue('')
      setComboOpen(false)
      return
    }
    onChange(newValue, false)
    setInputValue(newValue)
    setComboOpen(false)
  }

  function handleCreateApp(name: string) {
    setDialogOpen(false)
    setComboOpen(false)
    onChange(name, true)
    setInputValue(name)
  }

  function handleClear() {
    onChange(null, false)
    setInputValue('')
  }

  return (
    <div className="flex flex-col gap-[12px]">
      {/* Label */}
      <div className="flex flex-col gap-[4px]">
        <label className="text-[14px] font-semibold text-foreground">
          Target Project
        </label>
        <p className="text-[12px] text-muted-foreground">
          Select an existing project or create a new one.
        </p>
      </div>

      {/* Combobox */}
      <Combobox.Root
        value={value}
        onValueChange={handleValueChange}
        onInputValueChange={(val) => setInputValue(val)}
        inputValue={inputValue}
        open={comboOpen}
        onOpenChange={setComboOpen}
      >
        <div className="relative flex items-center">
          <Combobox.Input
            placeholder="Search projects..."
            className={cn(
              'w-full rounded-lg border border-input bg-transparent px-[12px] py-[8px] pr-[64px]',
              'text-[14px] text-foreground placeholder:text-muted-foreground',
              'outline-none transition-colors',
              'focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50',
            )}
          />

          <Combobox.Trigger
            className="absolute right-[8px] flex items-center justify-center rounded p-[4px] text-muted-foreground hover:text-foreground transition-colors focus-visible:ring-1 focus-visible:ring-ring outline-none"
            aria-label="Open project list"
          >
            {value ? (
              <button
                type="button"
                onPointerDown={(e) => { e.stopPropagation(); handleClear() }}
                className="flex items-center justify-center rounded p-[2px] text-muted-foreground hover:text-foreground transition-colors"
                aria-label="Clear selection"
              >
                <X size={14} aria-hidden="true" />
              </button>
            ) : (
              <ChevronDown size={14} aria-hidden="true" />
            )}
          </Combobox.Trigger>
        </div>

        <Combobox.Portal>
          <Combobox.Positioner sideOffset={4} className="isolate z-50">
            <Combobox.Popup
              className={cn(
                'max-h-[240px] overflow-y-auto rounded-lg border border-border bg-popover',
                'text-popover-foreground shadow-md ring-1 ring-foreground/10',
                'w-(--anchor-width) min-w-[160px]',
                'origin-(--transform-origin)',
                'duration-100',
                'data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95',
                'data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95',
                'data-[side=bottom]:slide-in-from-top-2',
                'data-[side=top]:slide-in-from-bottom-2',
              )}
            >
              <Combobox.List className="p-[4px]">
                {filteredApps.length === 0 && (
                  <div className="px-[12px] py-[8px] text-[13px] text-muted-foreground text-center">
                    No projects found
                  </div>
                )}

                {filteredApps.map((item) => (
                  <Combobox.Item
                    key={item}
                    value={item}
                    className={cn(
                      'relative flex w-full cursor-default items-center rounded-md px-[12px] py-[8px]',
                      'text-[13px] outline-none select-none',
                      'focus:bg-accent focus:text-accent-foreground',
                      'data-highlighted:bg-accent data-highlighted:text-accent-foreground',
                    )}
                  >
                    {item}
                  </Combobox.Item>
                ))}

                {/* New App option — always shown at the bottom */}
                <Combobox.Item
                  value="__new_app__"
                  className={cn(
                    'relative flex w-full cursor-default items-center gap-[8px] rounded-md px-[12px] py-[8px]',
                    'text-[13px] outline-none select-none text-primary font-medium',
                    'focus:bg-accent focus:text-accent-foreground',
                    'data-highlighted:bg-accent data-highlighted:text-accent-foreground',
                    'border-t border-border mt-[4px] pt-[8px]',
                  )}
                >
                  <FolderPlus size={14} />
                  New Project...
                </Combobox.Item>
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>

      {/* New App creation dialog */}
      <NewAppDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onCreate={handleCreateApp}
      />
    </div>
  )
}
