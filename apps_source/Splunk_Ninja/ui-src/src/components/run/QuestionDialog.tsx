import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { StopBuild } from '@/components/run/StopBuild'
import { Input } from '@/components/ui/input'
import { answerQuestion, describeError } from '@/lib/gateway'
import type { Question, QuestionEvent } from '@/lib/runEvents'
import type { FollowedRun } from '@/stores/runStore'
import { useWorkflowStore } from '@/stores/workflowStore'

interface Choice {
  picked: string[]
  text: string
}

const NO_CHOICE: Choice = { picked: [], text: '' }

/** What the gateway gets: picked labels and typed text, joined with ", ". */
function toAnswer({ picked, text }: Choice): string {
  return [...picked, text.trim()].filter(Boolean).join(', ')
}

/**
 * Claude's question to the user, over the page.
 *
 * It cannot be dismissed, because the build waits for the answer. It closes when
 * the gateway reports the question as answered, here or in another tab.
 */
export function QuestionDialog({ event, followed }: { event: QuestionEvent; followed: FollowedRun }) {
  const { runId, stopping, stopError } = followed
  const [choices, setChoices] = useState<Record<string, Choice>>({})
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const formRef = useRef<HTMLFormElement>(null)

  useEffect(() => {
    formRef.current?.querySelector<HTMLElement>('button, input')?.focus()
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = previous }
  }, [])

  const choiceFor = (q: Question) => choices[q.question] ?? NO_CHOICE
  const complete = event.questions.every((q) => toAnswer(choiceFor(q)) !== '')

  async function submit() {
    setSending(true)
    setError(null)
    try {
      await answerQuestion(
        runId,
        event.question_id,
        Object.fromEntries(event.questions.map((q) => [q.question, toAnswer(choiceFor(q))])),
      )
    } catch (err) {
      setError(`Your answer was not sent. ${describeError(err)}`)
      setSending(false)
    }
  }

  // The app root carries the theme variables, so the dialog has to live inside it.
  return createPortal(
    <div
      className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/70 p-[24px]"
      role="dialog"
      aria-modal="true"
      aria-label="Claude has a question"
    >
      <form
        ref={formRef}
        className="surface w-full max-w-[640px] rounded-lg p-[24px] flex flex-col gap-[20px]"
        onSubmit={(e) => {
          e.preventDefault()
          if (complete && !sending) void submit()
        }}
      >
        {event.questions.map((q) => (
          <QuestionField
            key={q.question}
            question={q}
            choice={choiceFor(q)}
            onChange={(choice) => setChoices((prev) => ({ ...prev, [q.question]: choice }))}
          />
        ))}

        {error && <p role="alert" className="text-[14px] text-red-300">{error}</p>}
        {stopError && <p role="alert" className="text-[14px] text-red-300">{stopError}</p>}

        <div className="flex items-center justify-between gap-[16px]">
          <div className="flex items-center gap-[14px]">
            <StopBuild runId={runId} stopping={stopping} />
            <p className="text-[13px] text-muted-foreground">The build waits for your answer.</p>
          </div>
          <Button type="submit" size="lg" disabled={!complete || sending} className="px-[18px]">
            {sending ? 'Sending...' : 'Send answer'}
          </Button>
        </div>
      </form>
    </div>,
    document.getElementById('ninja-root') ?? document.body,
  )
}

interface QuestionFieldProps {
  question: Question
  choice: Choice
  onChange: (choice: Choice) => void
}

function QuestionField({ question: q, choice, onChange }: QuestionFieldProps) {
  const themes = useWorkflowStore((s) => s.themeList)

  function toggle(label: string) {
    if (!q.multiSelect) return onChange({ picked: [label], text: '' })
    const picked = choice.picked.includes(label)
      ? choice.picked.filter((l) => l !== label)
      : [...choice.picked, label]
    onChange({ ...choice, picked })
  }

  return (
    <fieldset className="flex flex-col gap-[10px] min-w-0">
      {q.header && <legend className="text-[13px] text-muted-foreground mb-[2px]">{q.header}</legend>}
      <p className="text-[17px] font-semibold text-foreground leading-[1.4]">{q.question}</p>

      {q.options.length > 0 && (
        <div className="flex flex-col rounded-md border border-white/10 divide-y divide-white/10 overflow-hidden">
          {q.options.map((option) => {
            const picked = choice.picked.includes(option.label)
            const colors = themes.find((t) => t.name === option.label)?.seriesColors.slice(0, 5)
            return (
              <button
                key={option.label}
                type="button"
                aria-pressed={picked}
                onClick={() => toggle(option.label)}
                className={[
                  'flex items-start gap-[10px] px-[14px] py-[10px] text-left transition-colors',
                  picked ? 'bg-primary/25' : 'hover:bg-white/[0.05]',
                ].join(' ')}
              >
                <span
                  aria-hidden="true"
                  className={[
                    'grid place-items-center shrink-0 w-[16px] h-[16px] mt-[3px] border',
                    q.multiSelect ? 'rounded-[3px]' : 'rounded-full',
                    picked ? 'bg-primary border-primary text-primary-foreground' : 'border-white/30',
                  ].join(' ')}
                >
                  {picked && <Check size={12} />}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[14px] font-medium text-foreground">{option.label}</span>
                  {option.description && (
                    <span className="block text-[13px] text-muted-foreground">{option.description}</span>
                  )}
                </span>
                {colors && (
                  <span className="flex shrink-0 mt-[4px]" aria-hidden="true">
                    {colors.map((c) => <span key={c} className="w-[16px] h-[14px]" style={{ backgroundColor: c }} />)}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      )}

      <Input
        type="text"
        value={choice.text}
        aria-label={`Your own answer: ${q.question}`}
        placeholder={q.options.length > 0 ? 'Or type your own answer' : 'Type your answer'}
        onChange={(e) => onChange({
          // Typing replaces a single choice and adds to a multiple one.
          picked: q.multiSelect ? choice.picked : [],
          text: e.target.value,
        })}
        className="text-[14px] h-[38px]"
      />
    </fieldset>
  )
}
