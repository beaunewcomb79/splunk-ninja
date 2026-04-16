import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useWorkflowStore } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface DashboardFilePickerProps {
  value: string | null
  onChange: (path: string | null) => void
  required?: boolean
  label?: string
}

// ── Helpers ──────────────────────────────────────────────────────────────────

/**
 * Extract the project name from a relative dashboard path.
 * e.g. "projects/Splunk_Ninja/dashboards/my-dash--ocean-breeze--v1.json" → "Splunk_Ninja"
 */
function getAppName(path: string): string {
  const parts = path.split('/')
  return parts[1] ?? 'unknown'
}

/**
 * Extract the filename from a relative dashboard path.
 * e.g. "projects/Splunk_Ninja/dashboards/my-dash--ocean-breeze--v1.json" → "my-dash--ocean-breeze--v1.json"
 */
function getFileName(path: string): string {
  const parts = path.split('/')
  return parts[parts.length - 1] ?? path
}

/**
 * Group dashboard paths by app name.
 * Returns a Map of appName → paths[] preserving sorted order.
 */
function groupByApp(paths: string[]): Map<string, string[]> {
  const groups = new Map<string, string[]>()
  for (const path of paths) {
    const app = getAppName(path)
    const existing = groups.get(app)
    if (existing) {
      existing.push(path)
    } else {
      groups.set(app, [path])
    }
  }
  return groups
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Shared dashboard file selector used by smart forms (update, deploy, optimize,
 * validate, theme, review). Reads dashboardList from workflowStore and renders
 * a grouped dropdown of relative dashboard file paths.
 *
 * Groups items by app name using SelectGroup + SelectLabel.
 * Falls back to a disabled "No dashboards found" state when list is empty.
 */
export function DashboardFilePicker({
  value,
  onChange,
  required,
  label = 'Dashboard File',
}: DashboardFilePickerProps) {
  const dashboardList = useWorkflowStore((s) => s.dashboardList)

  const isEmpty = dashboardList.length === 0
  const grouped = groupByApp(dashboardList)

  return (
    <div className="flex flex-col gap-[4px]">
      <Label className="text-[12px] text-muted-foreground">
        {label}
        {required && <span className="text-destructive ml-[2px]">*</span>}
      </Label>

      {isEmpty ? (
        <Select disabled>
          <SelectTrigger className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring">
            <SelectValue placeholder="No dashboards found" />
          </SelectTrigger>
          <SelectContent className="glass-panel border-border" />
        </Select>
      ) : (
        <Select
          value={value ?? ''}
          onValueChange={(val) => onChange(val || null)}
        >
          <SelectTrigger className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring">
            <SelectValue placeholder="Select dashboard..." />
          </SelectTrigger>
          <SelectContent className="glass-panel border-border">
            {Array.from(grouped.entries()).map(([appName, paths]) => (
              <SelectGroup key={appName}>
                <SelectLabel>{appName}</SelectLabel>
                {paths.map((path) => (
                  <SelectItem key={path} value={path}>
                    {getFileName(path)}
                  </SelectItem>
                ))}
              </SelectGroup>
            ))}
          </SelectContent>
        </Select>
      )}
    </div>
  )
}
