import { useState, useEffect, useRef } from 'react'
import { Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Checkbox } from '@/components/ui/checkbox'
import { useWorkflowStore, type QuestionPayload, type ThemeData } from '@/stores/workflowStore'
import { CarouselInline } from '@/components/themes/CarouselInline'

// ── Theme question detection ──────────────────────────────────────────────

/**
 * Detect if a question is asking the user to pick a theme.
 * A question is considered a theme question if any of its option labels
 * matches a loaded theme name. Falls back to false if themeList is empty
 * (graceful degradation — shows standard dropdown instead).
 */
function isThemeQuestion(
  question: QuestionPayload['questions'][number],
  themeList: ThemeData[],
): boolean {
  if (!question.options?.length || themeList.length === 0) return false
  const themeNames = new Set(themeList.map((t) => t.name))
  return question.options.some((o) => themeNames.has(o.label))
}

interface QuestionFormProps {
  question: QuestionPayload
  onAnswer: (toolUseId: string, answer: string) => void
}

export function QuestionForm({ question, onAnswer }: QuestionFormProps) {
  const [submitting, setSubmitting] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  const themeList = useWorkflowStore((s) => s.themeList)

  // Per-question state: singleSelect value, multiSelect selected set, textarea value
  const [singleSelects, setSingleSelects] = useState<Record<number, string>>({})
  const [multiSelects, setMultiSelects] = useState<Record<number, string[]>>({})
  const [textValues, setTextValues] = useState<Record<number, string>>({})

  // Focus trap: first focusable element receives focus on mount
  useEffect(() => {
    const firstFocusable = formRef.current?.querySelector<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    )
    firstFocusable?.focus()
  }, [])

  function getAnswerForQuestion(idx: number, q: QuestionPayload['questions'][number]): string {
    if (q.options && q.options.length > 0) {
      if (q.multiSelect) {
        return (multiSelects[idx] ?? []).join(', ')
      } else {
        return singleSelects[idx] ?? ''
      }
    }
    return textValues[idx] ?? ''
  }

  async function handleSubmit() {
    // Format answers: join all questions into a combined answer string
    const answers = question.questions.map((q, idx) =>
      getAnswerForQuestion(idx, q)
    )
    const combined = answers.join('\n')

    setSubmitting(true)
    try {
      await onAnswer(question.tool_use_id, combined)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form
      ref={formRef}
      aria-label="Agent question"
      className="glass-panel border-2 border-ring rounded-md p-[24px]"
      onSubmit={(e) => {
        e.preventDefault()
        void handleSubmit()
      }}
    >
      {/* Paused banner */}
      <p className="text-[12px] text-[var(--color-step-running)] mb-[8px]">
        Agent is waiting for your answer.
      </p>

      {question.questions.map((q, idx) => (
        <div key={idx} className="mb-[16px]">
          {/* Header */}
          <p className="text-[14px] font-semibold text-foreground mb-[4px]">
            {q.header}
          </p>
          {/* Question text */}
          <p className="text-[14px] text-foreground mb-[16px]">
            {q.question}
          </p>

          {/* Render input variant: theme carousel, multi-select, single-select, or textarea */}
          {q.options && q.options.length > 0 && isThemeQuestion(q, themeList) ? (
            // Theme question — render carousel instead of dropdown
            <CarouselInline
              themes={themeList}
              onSelect={(themeName) => {
                if (themeName) {
                  void onAnswer(question.tool_use_id, themeName)
                }
              }}
            />
          ) : q.options && q.options.length > 0 ? (
            q.multiSelect ? (
              // Multi-select checkboxes
              <div className="flex flex-col gap-[8px]">
                {q.options.map((option) => {
                  const selected = multiSelects[idx] ?? []
                  const isChecked = selected.includes(option.label)
                  return (
                    <div key={option.label} className="flex items-start gap-[8px]">
                      <Checkbox
                        id={`q${idx}-${option.label}`}
                        checked={isChecked}
                        onCheckedChange={(checked) => {
                          setMultiSelects((prev) => {
                            const current = prev[idx] ?? []
                            if (checked) {
                              return { ...prev, [idx]: [...current, option.label] }
                            } else {
                              return { ...prev, [idx]: current.filter((v) => v !== option.label) }
                            }
                          })
                        }}
                        className="mt-[2px] data-[state=checked]:bg-primary data-[state=checked]:border-primary"
                      />
                      <Label
                        htmlFor={`q${idx}-${option.label}`}
                        className="flex flex-col text-foreground cursor-pointer"
                      >
                        <span className="text-[14px]">{option.label}</span>
                        {option.description && (
                          <span className="text-[12px] text-muted-foreground">
                            {option.description}
                          </span>
                        )}
                      </Label>
                    </div>
                  )
                })}
              </div>
            ) : (
              // Single-select dropdown
              <Select
                value={singleSelects[idx] ?? ''}
                onValueChange={(value) => {
                  if (value !== null) setSingleSelects((prev) => ({ ...prev, [idx]: value }))
                }}
              >
                <SelectTrigger className="glass-input border-border text-foreground w-full">
                  <SelectValue placeholder="Select an option..." />
                </SelectTrigger>
                <SelectContent className="glass-panel border-border">
                  {q.options.map((option) => (
                    <SelectItem key={option.label} value={option.label}>
                      <span>{option.label}</span>
                      {option.description && (
                        <span className="text-[12px] text-muted-foreground ml-[8px]">
                          {option.description}
                        </span>
                      )}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

            )
          ) : (
            // Free-text textarea
            <Textarea
              value={textValues[idx] ?? ''}
              onChange={(e) =>
                setTextValues((prev) => ({ ...prev, [idx]: e.target.value }))
              }
              placeholder="Type your answer..."
              className="glass-input border-border text-foreground font-mono text-[13px]"
              disabled={submitting}
            />
          )}
        </div>
      ))}

      {/* Submit button */}
      <Button
        type="submit"
        disabled={submitting}
        className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold"
      >
        {submitting && <Loader2 className="h-4 w-4 animate-spin mr-[4px]" />}
        Submit Answer
      </Button>
    </form>
  )
}
