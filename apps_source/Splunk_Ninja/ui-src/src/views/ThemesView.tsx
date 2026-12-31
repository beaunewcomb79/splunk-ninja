import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { beginRun } from '@/lib/runActions'
import { RunButton } from '@/components/run/RunButton'
import { StartErrorNote } from '@/components/run/StartErrorNote'
import { ThemeScrollStrip } from '@/components/themes/ThemeScrollStrip'
import { ThemeMetaPanel } from '@/components/themes/ThemeMetaPanel'
import { ThemeCreateForm } from '@/components/themes/ThemeCreateForm'

// ── Component ─────────────────────────────────────────────────────────────────

/** Browse themes, apply one to a dashboard, or create a new one. */
export function ThemesView() {
  // Browse sub-state: which tab is active (THM-01)
  const [browseTab, setBrowseTab] = useState<'browse' | 'create'>('browse')

  // Currently selected theme in the carousel
  const [selectedThemeIndex, setSelectedThemeIndex] = useState(0)

  // Pre-cache themes so carousel is ready (Pitfall 5)
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()

  const { themeList, setProjectList, setIndexList } = useWorkflowStore()
  const navigate = useNavigate()

  // ── Load context (app names, index names) from gateway on mount ─────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return

    fetch(`${gatewayUrl}/ui/context`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return
        return res.json()
      })
      .then((data: { projects?: string[]; indexes?: string[] } | undefined) => {
        if (data?.projects) setProjectList(data.projects)
        if (data?.indexes) setIndexList(data.indexes)
      })
      .catch(() => {
        // Gateway unreachable or endpoint missing — dropdowns omitted gracefully
      })
  }, [gatewayUrl, gwStatus, authToken, setProjectList, setIndexList])

  // Every run is shown on the Dashboards page.
  const handleRun = async (commandName: string, args: string) => {
    if (await beginRun(commandName, args)) navigate('/dashboards')
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div>
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-foreground">Themes</h1>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          Browse existing themes or create a new one.
        </p>
      </div>

      {/* Browse / Create tab pills (per THM-01) */}
      <div className="flex gap-[4px] mt-[16px]">
        <button
          type="button"
          onClick={() => setBrowseTab('browse')}
          className={[
            'px-[16px] py-[6px] rounded-full text-[13px] font-medium transition-colors duration-150',
            browseTab === 'browse'
              ? 'bg-primary text-primary-foreground'
              : 'bg-transparent text-muted-foreground hover:text-foreground',
          ].join(' ')}
        >
          Browse
        </button>
        <button
          type="button"
          onClick={() => setBrowseTab('create')}
          className={[
            'px-[16px] py-[6px] rounded-full text-[13px] font-medium transition-colors duration-150',
            browseTab === 'create'
              ? 'bg-primary text-primary-foreground'
              : 'bg-transparent text-muted-foreground hover:text-foreground',
          ].join(' ')}
        >
          Create
        </button>
      </div>

      {/* Browse tab content — details card + carousel combined into one unified card */}
      {browseTab === 'browse' && (
        <>
          <div className="mt-[24px] rounded-[12px] border border-border bg-white/[0.02] p-[20px] flex flex-col gap-[20px]">
            {/* Metadata Panel (TH-06) — moved ABOVE the carousel per user request.
                Renders only when themes exist and one is selected; placeholder keeps
                the combined card height stable during empty-state. */}
            {themeList.length > 0 && themeList[selectedThemeIndex] ? (
              <ThemeMetaPanel theme={themeList[selectedThemeIndex]} />
            ) : (
              <div className="text-[13px] text-muted-foreground">
                Select a theme to see details.
              </div>
            )}

            {/* Thin divider between the two sub-sections of the combined card */}
            <div className="h-px bg-border/60" />

            {/* Scroll Strip Carousel (TH-05) */}
            <ThemeScrollStrip
              themes={themeList}
              selectedIndex={selectedThemeIndex}
              onSelect={setSelectedThemeIndex}
            />
          </div>

          <div className="mt-[16px]">
            <RunButton
              onClick={() => { void handleRun('dash:studio:theme', themeList[selectedThemeIndex].name) }}
              disabled={!themeList[selectedThemeIndex]}
            >
              Apply {themeList[selectedThemeIndex]?.name ?? 'Theme'} to a Dashboard
            </RunButton>
          </div>
        </>
      )}

      {/* Create tab content */}
      {browseTab === 'create' && (
        <ThemeCreateForm onRun={handleRun} />
      )}

      <div className="mt-[12px]"><StartErrorNote /></div>
    </div>
  )
}
