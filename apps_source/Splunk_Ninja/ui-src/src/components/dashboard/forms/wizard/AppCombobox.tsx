import { useState } from 'react'
import { Combobox } from '@base-ui/react/combobox'
import { X, ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'

// ── Validation ────────────────────────────────────────────────────────────────

/** T-19-01: Validate app name — prevents shell injection via --app CLI arg */
const APP_NAME_REGEX = /^[a-z0-9_-]+$/

function validateAppName(name: string): string | null {
  if (!name) return null
  if (!APP_NAME_REGEX.test(name)) {
    return 'App names: lowercase a-z, 0-9, underscore, or hyphen only'
  }
  return null
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface AppComboboxProps {
  apps: string[]
  value: string | null
  onChange: (app: string | null, isNew: boolean) => void
}

// ── Constants ─────────────────────────────────────────────────────────────────

/** Sentinel value that represents the "Create new app" option in the list */
const CREATE_OPTION_PREFIX = '__create__:'

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Controlled combobox for Splunk app selection with inline new-app creation.
 * Uses @base-ui/react Combobox primitives for accessible keyboard navigation.
 *
 * - Filters existing apps by typed input (case-insensitive includes)
 * - Shows "+ Create: {name}" option when typed value is valid and not in list
 * - Shows validation error when typed value contains invalid characters
 * - Clear (X) button resets selection
 *
 * T-19-01 mitigated: app name regex enforced before enabling Create option.
 *
 * WIZ-03: Combobox for app selection with inline create capability.
 */
export function AppCombobox({ apps, value, onChange }: AppComboboxProps) {
  const [inputValue, setInputValue] = useState(value ?? '')

  const trimmed = inputValue.trim()
  const validationError = trimmed.length > 0 ? validateAppName(trimmed) : null

  // Filter existing apps by typed input
  const filteredApps = apps.filter((app) =>
    app.toLowerCase().includes(trimmed.toLowerCase())
  )

  // Show Create option only when trimmed value is non-empty, valid, and not already in apps list
  const showCreateOption =
    trimmed.length >= 1 &&
    validationError === null &&
    !apps.some((app) => app.toLowerCase() === trimmed.toLowerCase())

  // Derived list of selectable items (strings)
  const items: string[] = [
    ...filteredApps,
    ...(showCreateOption ? [`${CREATE_OPTION_PREFIX}${trimmed}`] : []),
  ]

  function handleValueChange(newValue: string | null) {
    if (!newValue) {
      onChange(null, false)
      setInputValue('')
      return
    }
    if (newValue.startsWith(CREATE_OPTION_PREFIX)) {
      const appName = newValue.slice(CREATE_OPTION_PREFIX.length)
      onChange(appName, true)
      setInputValue(appName)
    } else {
      onChange(newValue, false)
      setInputValue(newValue)
    }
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
          Target App
        </label>
        <p className="text-[12px] text-muted-foreground">
          Select an existing Splunk app or type a new name to create one.
        </p>
      </div>

      {/* Combobox */}
      <Combobox.Root
        value={value}
        onValueChange={handleValueChange}
        onInputValueChange={(val) => setInputValue(val)}
        inputValue={inputValue}
      >
        {/* Input + clear button wrapper */}
        <div className="relative flex items-center">
          <Combobox.Input
            placeholder="Search or type an app name..."
            className={cn(
              'w-full rounded-lg border border-input bg-transparent px-[12px] py-[8px] pr-[64px]',
              'text-[14px] text-foreground placeholder:text-muted-foreground',
              'outline-none transition-colors',
              'focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50',
              validationError && 'border-destructive focus-visible:border-destructive focus-visible:ring-destructive/30'
            )}
          />

          {/* Trigger (chevron) */}
          <Combobox.Trigger
            className="absolute right-[8px] flex items-center justify-center rounded p-[4px] text-muted-foreground hover:text-foreground transition-colors focus-visible:ring-1 focus-visible:ring-ring outline-none"
            aria-label="Open app list"
          >
            {value ? (
              /* Clear button */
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

        {/* Validation error */}
        {validationError && (
          <p className="text-[12px] text-destructive mt-[-4px]" role="alert">
            {validationError}
          </p>
        )}

        {/* Dropdown popup */}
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
                {items.length === 0 && !showCreateOption && (
                  <Combobox.Empty className="px-[12px] py-[8px] text-[13px] text-muted-foreground text-center">
                    No apps found
                  </Combobox.Empty>
                )}

                {items.map((item) => {
                  const isCreate = item.startsWith(CREATE_OPTION_PREFIX)
                  const displayLabel = isCreate
                    ? `+ Create: ${item.slice(CREATE_OPTION_PREFIX.length)}`
                    : item

                  return (
                    <Combobox.Item
                      key={item}
                      value={item}
                      className={cn(
                        'relative flex w-full cursor-default items-center rounded-md px-[12px] py-[8px]',
                        'text-[13px] outline-none select-none',
                        'focus:bg-accent focus:text-accent-foreground',
                        'data-highlighted:bg-accent data-highlighted:text-accent-foreground',
                        'data-disabled:pointer-events-none data-disabled:opacity-50',
                        isCreate && 'text-primary font-medium'
                      )}
                    >
                      <Combobox.ItemText>{displayLabel}</Combobox.ItemText>
                    </Combobox.Item>
                  )
                })}
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
    </div>
  )
}
