import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import type { InterviewQuestion } from '@/stores/interviewStore'

interface ClarifyingQuestionPanelProps {
  question: InterviewQuestion
  questionIndex: number
  totalQuestions: number
  onAnswer: (answer: string) => void
}

export function ClarifyingQuestionPanel({
  question,
  questionIndex,
  totalQuestions,
  onAnswer,
}: ClarifyingQuestionPanelProps) {
  const [freeTextValue, setFreeTextValue] = useState('')

  // Reset free-text when question changes (INT-06)
  useEffect(() => {
    setFreeTextValue('')
  }, [questionIndex])

  return (
    <div className="glass-panel rounded-md p-[16px] flex flex-col gap-[12px]">
      {/* Question counter */}
      <p className="text-[12px] text-muted-foreground">
        Question {questionIndex + 1} of {totalQuestions}
      </p>

      {/* Question text */}
      <p className="text-[14px] font-semibold text-foreground">
        {question.text}
      </p>

      {/* Option buttons — clicking immediately submits (one question at a time) */}
      {question.options.length > 0 && (
        <div className="flex flex-col gap-[8px]">
          {question.options.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => onAnswer(option)}
              className={[
                'glass-panel rounded-md p-[10px] cursor-pointer border border-border w-full text-left',
                'hover:border-[var(--color-link-blue)] transition-colors duration-200',
                'focus-visible:ring-1 focus-visible:ring-ring',
              ].join(' ')}
            >
              <span className="text-[13px] text-foreground">{option}</span>
            </button>
          ))}
        </div>
      )}

      {/* Free-text fallback (INT-06) */}
      {question.allows_free_text && (
        <div className="flex flex-col gap-[8px] mt-[8px]">
          <p className="text-[12px] text-muted-foreground">Or type your own answer:</p>
          <Textarea
            value={freeTextValue}
            onChange={(e) => setFreeTextValue(e.target.value)}
            placeholder="Type your answer..."
            className="glass-input border-border text-foreground font-mono text-[13px]"
          />
          <Button
            type="button"
            onClick={() => onAnswer(freeTextValue)}
            disabled={!freeTextValue.trim()}
            className="bg-primary text-primary-foreground hover:bg-primary/80 text-[13px] font-semibold w-fit"
          >
            Submit
          </Button>
        </div>
      )}
    </div>
  )
}
