import { useState, useEffect, useRef } from 'react'
import { Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Checkbox } from '@/components/ui/checkbox'
import { useWorkflowStore, type QuestionPayload, type ThemeData } from '@/stores/workflowStore'
import { CarouselInline } from '@/components/themes/CarouselInline'

// ── Theme question detection ──────────────────────────────────────────────

/**
 * Detect if a question is asking the user to pick a theme.
 * A question is considered a theme question if any of its option labels
 * matches a loaded theme name. Falls back to false if themeList is empty
 * (graceful degradation — shows standard button cards instead).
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
  onAnswer: (toolUseId: string, answers: Record<string, string>) => void
}

export function QuestionForm({ question, onAnswer }: QuestionFormProps) {
  const [submitting, setSubmitting] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  const themeList = useWorkflowStore((s) => s.themeList)

  // Per-question state: multiSelect selected set, textarea value
  // singleSelect no longer uses local state — submits immediately on click (per DB-10)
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
      }
    }
    return textValues[idx] ?? ''
  }

  async function handleSubmit() {
    // Build answers dict: map each question text to its answer value
    const answersDict: Record<string, string> = {}
    question.questions.forEach((q, idx) => {
      answersDict[q.question] = getAnswerForQuestion(idx, q)
    })

    setSubmitting(true)
    try {
      await onAnswer(question.tool_use_id, answersDict)
    } finally {
      setSubmitting(false)
    }
  }

  // Hide submit button when all questions are single-select with options (they submit on click)
  const hasSingleSelectOnly = question.questions.every(
    (q) => q.options && q.options.length > 0 && !q.multiSelect && !isThemeQuestion(q, themeList)
  )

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

          {/* Render input variant: theme carousel, multi-select, single-select button cards, or textarea */}
          {q.options && q.options.length > 0 && isThemeQuestion(q, themeList) ? (
            // Theme question — render carousel instead of button cards
            <CarouselInline
              themes={themeList}
              onSelect={(themeName) => {
                if (themeName) {
                  const answersDict: Record<string, string> = { [q.question]: themeName }
                  void onAnswer(question.tool_use_id, answersDict)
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
              // Single-select glass-panel button cards — clicking immediately submits (per DB-10)
              <div className="flex flex-col gap-[8px]">
                {q.options.map((option) => (
                  <button
                    key={option.label}
                    type="button"
                    onClick={() => {
                      const answersDict: Record<string, string> = { [q.question]: option.label }
                      void onAnswer(question.tool_use_id, answersDict)
                    }}
                    className={[
                      'glass-panel rounded-md p-[8px] cursor-pointer border border-border w-full text-left',
                      'hover:border-[var(--color-link-blue)] transition-colors duration-200',
                      'focus-visible:ring-1 focus-visible:ring-ring',
                    ].join(' ')}
                  >
                    <span className="text-[14px] font-semibold text-foreground block">{option.label}</span>
                    {option.description && (
                      <span className="text-[12px] text-muted-foreground">{option.description}</span>
                    )}
                  </button>
                ))}
              </div>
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

      {/* Submit button — hidden for pure single-select questions (they submit on click) */}
      {!hasSingleSelectOnly && (
        <Button
          type="submit"
          disabled={submitting}
          className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold"
        >
          {submitting && <Loader2 className="h-4 w-4 animate-spin mr-[4px]" />}
          Submit Answer
        </Button>
      )}
    </form>
  )
}
