import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { ThemeCarousel } from '@/components/themes/ThemeCarousel'

/**
 * Theme browser view — primary content for the Themes nav section.
 * Fetches available themes from the gateway and displays them in a 3D carousel.
 */
export function ThemesView() {
  useThemeList()
  const themeList = useWorkflowStore((s) => s.themeList)

  return (
    <div className="flex flex-col gap-[24px]">
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-foreground">Theme Browser</h1>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          Browse and preview dashboard themes.
        </p>
      </div>

      {/* Carousel */}
      <ThemeCarousel themes={themeList} />
    </div>
  )
}
