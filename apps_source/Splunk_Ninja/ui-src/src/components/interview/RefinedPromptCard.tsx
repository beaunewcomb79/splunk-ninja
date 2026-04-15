import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

interface RefinedPromptCardProps {
  initialPrompt: string
  onBuild: (finalPrompt: string) => void
}

export function RefinedPromptCard({ initialPrompt, onBuild }: RefinedPromptCardProps) {
  const [editedPrompt, setEditedPrompt] = useState(initialPrompt)

  return (
    <div className="glass-panel rounded-md p-[16px] flex flex-col gap-[12px]">
      {/* Header */}
      <h4 className="text-[15px] font-semibold text-foreground">Your refined prompt</h4>

      {/* Subtext */}
      <p className="text-[13px] text-muted-foreground">
        Review and edit the prompt below before building your dashboard.
      </p>

      {/* Editable textarea (INT-07) */}
      <Textarea
        value={editedPrompt}
        onChange={(e) => setEditedPrompt(e.target.value)}
        className="glass-input border-border text-foreground text-[13px] min-h-[160px] resize-y"
        placeholder="Your refined prompt..."
      />

      {/* Character count */}
      <p className="text-[11px] text-right text-muted-foreground">
        {editedPrompt.length} characters
      </p>

      {/* Build Dashboard CTA (INT-08) */}
      <Button
        type="button"
        onClick={() => onBuild(editedPrompt)}
        disabled={!editedPrompt.trim()}
        className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold px-[24px] py-[12px] rounded-lg w-full"
      >
        Build Dashboard
      </Button>
    </div>
  )
}
