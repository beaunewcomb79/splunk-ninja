import { useEffect, useRef, useState } from 'react'
import { Select } from '@base-ui/react/select'
import { X, ChevronDown, FolderPlus } from 'lucide-react'
import { cn } from '@/lib/utils'

// ── Validation ────────────────────────────────────────────────────────────────

// Matches backend regex in agent-gateway/src/ui/router.py `create_project` (Phase 51 PROJ-01):
// lowercase letters, digits, hyphens; starts with a letter; 1-100 chars.
const PROJECT_NAME_REGEX = /^[a-z][a-z0-9-]{0,99}$/

function validateProjectName(name: string): string | null {
  if (!name.trim()) return 'Project name cannot be empty'
  if (name.length > 100) return 'Project name must be 100 characters or less'
  if (!PROJECT_NAME_REGEX.test(name)) {
    return 'Project names must start with a lowercase letter and contain only lowercase letters, numbers, and hyphens'
  }
  return null
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface AppComboboxProps {
  apps: string[]
  value: string | null
  onChange: (app: string | null, isNew: boolean) => void
  // PROJ-02 — gateway connection info for POST /ui/projects.
  // OPTIONAL so callers that pre-date Plan 52-02 keep compiling; when absent,
  // handleCreateApp throws "Gateway not connected" which surfaces inline.
  // CreateWizard always supplies these from useGatewayStore.
  gatewayUrl?: string | null
  authToken?: string | null
  // PROJ-04 — parent-provided refetch of /ui/context after successful creation.
  // Returns a promise so the dialog can await the list refresh before auto-selecting.
  onProjectCreated?: (name: string) => Promise<void>
}

// ── New App Dialog ────────────────────────────────────────────────────────────

interface NewAppDialogProps {
  open: boolean
  onClose: () => void
  // PROJ-02 — async so the dialog can await the POST /ui/projects response
  // before closing. Resolve → success (dialog closes). Reject → error shown inline.
  onCreate: (name: string) => Promise<void>
}

function NewAppDialog({ open, onClose, onCreate }: NewAppDialogProps) {
  const [name, setName] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [backendError, setBackendError] = useState<string | null>(null)
  const validationError = name.trim() ? validateProjectName(name.trim()) : null

  // Reset state whenever the dialog re-opens so stale error messages / names
  // don't leak across sessions.
  useEffect(() => {
    if (open) {
      setName('')
      setSubmitting(false)
      setBackendError(null)
    }
  }, [open])

  async function handleSubmit() {
    if (!name.trim() || validationError || submitting) return
    setSubmitting(true)
    setBackendError(null)
    try {
      // onCreate resolves only on 200 — the parent closes the dialog in that path.
      await onCreate(name.trim())
    } catch (err) {
      // Parent rejects with an Error whose message is the backend detail.message
      // (or a generic network-error string). Surface inline and let the user retry.
      const msg = err instanceof Error ? err.message : 'Unknown error'
      setBackendError(msg)
      setSubmitting(false)
    }
  }

  if (!open) return null

  // Show the FIRST of: validation error (local regex) → backend error (from POST).
  const displayError = validationError ?? backendError

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop — don't allow dismiss mid-POST so the user can't race the fetch */}
      <div className="absolute inset-0 bg-black/60" onClick={submitting ? undefined : onClose} />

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
            onChange={(e) => {
              setName(e.target.value)
              // Clear backend error on new typing so the user can retry after a 400/409.
              if (backendError) setBackendError(null)
            }}
            placeholder="my-dashboard-project"
            autoFocus
            disabled={submitting}
            className={cn(
              'w-full rounded-lg border px-[12px] py-[8px] text-[14px] text-foreground',
              'glass-input border-border placeholder:text-muted-foreground',
              'outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50',
              'disabled:opacity-60',
              displayError && 'border-destructive focus-visible:border-destructive focus-visible:ring-destructive/30'
            )}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && name.trim() && !validationError && !submitting) {
                void handleSubmit()
              }
            }}
          />
          {displayError && (
            <p className="text-[12px] text-destructive" role="alert">{displayError}</p>
          )}
        </div>

        <div className="flex justify-end gap-[8px] mt-[8px]">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="px-[16px] py-[8px] text-[14px] rounded-lg text-muted-foreground hover:text-foreground transition-colors disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => { void handleSubmit() }}
            disabled={!name.trim() || !!validationError || submitting}
            className="px-[16px] py-[8px] text-[14px] rounded-lg bg-primary text-primary-foreground font-semibold hover:bg-primary/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-[6px]"
          >
            {submitting && (
              <span
                className="animate-spin inline-block w-[12px] h-[12px] border-2 border-current border-t-transparent rounded-full"
                aria-hidden="true"
              />
            )}
            {submitting ? 'Creating...' : 'Create Project'}
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Select-based picker for existing projects, with "New Project..." dialog.
 *
 * Uses @base-ui/react Select (not Combobox) — Combobox's controlled open state
 * races with its internal setOpen after an item press and leaves the popup
 * stuck open. Select has no such race and closes reliably.
 *
 * - "New Project..." option at the bottom opens a creation dialog
 * - Clear button on the trigger resets the selection
 * - Project names must match the backend kebab-case regex (^[a-z][a-z0-9-]{0,99}$).
 *   Creating a project POSTs to `/ui/projects`; the dialog only closes on 200.
 */
export function AppCombobox({ apps, value, onChange, gatewayUrl, authToken, onProjectCreated }: AppComboboxProps) {
  const [dialogOpen, setDialogOpen] = useState(false)
  const [selectOpen, setSelectOpen] = useState(false)
  // Use actionsRef to disable base-ui's built-in close-animation tracking.
  // Its useOpenChangeComplete hook schedules unmount via rAF + element.getAnimations(),
  // which in this wizard never resolves — the popup gets stuck with data-closed +
  // data-ending-style forever. With actionsRef set, base-ui disables that hook and
  // exposes a manual `unmount()` action we can call ourselves after `open` flips to false.
  const selectActionsRef = useRef<{ unmount: () => void } | null>(null)

  // PROJ-05 / PITFALLS.md §Pitfall 9: For base-ui Combobox, force-closing in
  // onValueChange is the anti-pattern — typing ALSO fires onValueChange, so the
  // popup closes mid-letter. This component uses base-ui SELECT, which has no
  // typeahead, so onValueChange fires only on an item press (never on keystroke).
  // The imperative setSelectOpen(false) below is therefore SAFE here and is
  // required for the `actionsRef.unmount()` pattern to flip the popup out
  // deterministically. DO NOT refactor back to Combobox without re-auditing.
  function handleValueChange(newValue: string | null) {
    // Setting open=false below triggers onOpenChange, which finalizes the unmount.
    setSelectOpen(false)
    if (newValue === '__new_app__') {
      setDialogOpen(true)
      return
    }
    onChange(newValue || null, false)
  }

  // PROJ-02 — POST /ui/projects BEFORE closing the dialog or calling onChange.
  // Only resolves on 200; rejects with the backend's detail.message on 400/409 so
  // the dialog surfaces it inline. After the parent's onProjectCreated refetch
  // completes, we call onChange(name, true) so the wizard's selectedProject state
  // updates and the new project is auto-selected in the dropdown (PROJ-04).
  async function handleCreateApp(name: string): Promise<void> {
    // gatewayUrl is required; authToken is optional — gateway runs in dev
    // mode when GATEWAY_TOKEN is unset and accepts requests without a Bearer
    // header. Only the URL being missing is a true "not connected" case.
    if (!gatewayUrl) {
      throw new Error('Gateway not connected')
    }
    let res: Response
    try {
      res = await fetch(`${gatewayUrl}/ui/projects`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        },
        body: JSON.stringify({ name }),
        signal: AbortSignal.timeout(15000),
      })
    } catch (err) {
      // Network / timeout / CORS — re-throw with a friendly prefix so the dialog can render it.
      throw new Error(err instanceof Error ? `Network error: ${err.message}` : 'Network error')
    }
    if (!res.ok) {
      // Surface FastAPI detail.message (Phase 51 router returns { detail: { error, message } }).
      // Fall back to HTTP status when the body shape is unexpected.
      let detailMessage = `HTTP ${res.status}`
      try {
        const body = (await res.json()) as unknown
        if (body && typeof body === 'object' && 'detail' in body) {
          const detail = (body as { detail: unknown }).detail
          if (typeof detail === 'string') detailMessage = detail
          else if (detail && typeof detail === 'object' && 'message' in detail) {
            const msg = (detail as { message: unknown }).message
            if (typeof msg === 'string') detailMessage = msg
          }
        }
      } catch {
        /* leave detailMessage as HTTP code */
      }
      throw new Error(detailMessage)
    }

    // 200 OK — refetch context so the new project appears in projectList BEFORE
    // onChange fires. Refetch failures are non-blocking: the project was created
    // successfully; the next page mount / buildListVersion bump will pick it up.
    if (onProjectCreated) {
      try {
        await onProjectCreated(name)
      } catch {
        /* non-blocking: project was created, list refresh just lagged */
      }
    }

    setDialogOpen(false)
    onChange(name, true)
  }

  function handleClear(e: React.MouseEvent) {
    // Prevent the trigger below from toggling the popup open
    e.stopPropagation()
    e.preventDefault()
    onChange(null, false)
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

      {/* PROJ-05: onOpenChange is the authoritative close handler (Select.Root
          fires it on outside-click, Escape, selection commit, and the keyboard
          Enter commit path). The imperative setSelectOpen(false) in
          handleValueChange also lands here — finalizing the unmount via
          actionsRef. This matches PITFALLS.md §Pitfall 9's guidance: close via
          the open-change channel, not by forcing state at the value-change
          level. For base-ui Select (no typeahead) the force-close in
          handleValueChange is an additional safety net, not the primary path. */}
      <Select.Root
        value={value ?? ''}
        onValueChange={handleValueChange}
        open={selectOpen}
        onOpenChange={(nextOpen) => {
          setSelectOpen(nextOpen)
          // actionsRef disables base-ui's built-in close tracker, so finalize every
          // close path (click-outside, Escape, selection) by calling unmount ourselves.
          if (!nextOpen) {
            queueMicrotask(() => { selectActionsRef.current?.unmount() })
          }
        }}
        actionsRef={selectActionsRef}
      >
        <Select.Trigger
          className={cn(
            'relative flex w-full items-center justify-between gap-[8px]',
            'rounded-lg border border-input bg-transparent px-[12px] py-[8px] pr-[40px]',
            'text-[14px] text-foreground',
            'outline-none transition-colors select-none',
            'focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50',
            'data-placeholder:text-muted-foreground',
          )}
          aria-label="Select project"
        >
          <Select.Value placeholder="Select a project...">
            {value || 'Select a project...'}
          </Select.Value>

          <span className="absolute right-[8px] flex items-center">
            {value ? (
              <span
                role="button"
                tabIndex={0}
                onMouseDown={handleClear}
                className="flex items-center justify-center rounded p-[4px] text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
                aria-label="Clear selection"
              >
                <X size={14} aria-hidden="true" />
              </span>
            ) : (
              <ChevronDown size={14} className="text-muted-foreground" aria-hidden="true" />
            )}
          </span>
        </Select.Trigger>

        <Select.Portal>
          <Select.Positioner sideOffset={4} alignItemWithTrigger={false} className="isolate z-50">
            <Select.Popup
              className={cn(
                'max-h-[240px] overflow-y-auto rounded-lg bg-popover',
                'text-popover-foreground shadow-md ring-1 ring-foreground/10',
                'w-(--anchor-width) min-w-[160px]',
                'origin-(--transform-origin)',
                'duration-100',
                'data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95',
                'data-[side=bottom]:slide-in-from-top-2',
                'data-[side=top]:slide-in-from-bottom-2',
              )}
            >
              <Select.List className="p-[4px]">
                {apps.length === 0 && (
                  <div className="px-[12px] py-[8px] text-[13px] text-muted-foreground text-center">
                    No projects yet
                  </div>
                )}

                {apps.map((item) => (
                  <Select.Item
                    key={item}
                    value={item}
                    className={cn(
                      'relative flex w-full cursor-default items-center rounded-md px-[12px] py-[8px]',
                      'text-[13px] outline-none select-none',
                      'data-highlighted:bg-accent data-highlighted:text-accent-foreground',
                    )}
                  >
                    <Select.ItemText>{item}</Select.ItemText>
                  </Select.Item>
                ))}

                {/* New Project option — always shown at the bottom */}
                <Select.Item
                  value="__new_app__"
                  className={cn(
                    'relative flex w-full cursor-default items-center gap-[8px] rounded-md px-[12px] py-[8px]',
                    'text-[13px] outline-none select-none text-primary font-medium',
                    'data-highlighted:bg-accent data-highlighted:text-accent-foreground',
                    apps.length > 0 && 'border-t border-border mt-[4px] pt-[8px]',
                  )}
                >
                  <FolderPlus size={14} />
                  <Select.ItemText>New Project...</Select.ItemText>
                </Select.Item>
              </Select.List>
            </Select.Popup>
          </Select.Positioner>
        </Select.Portal>
      </Select.Root>

      {/* New App creation dialog */}
      <NewAppDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onCreate={handleCreateApp}
      />
    </div>
  )
}
