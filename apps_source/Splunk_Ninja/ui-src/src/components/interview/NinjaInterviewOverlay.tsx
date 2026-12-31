import { useEffect } from 'react'
import { Loader2 } from 'lucide-react'
import { AnimatePresence, motion } from 'framer-motion'
import { useInterviewStore } from '@/stores/interviewStore'
import { NinjaHero } from './NinjaHero'
import { UnderstandingCard } from './UnderstandingCard'
import { ClarifyingQuestionPanel } from './ClarifyingQuestionPanel'
import { RefinedPromptCard } from './RefinedPromptCard'

// ── Animation variants ────────────────────────────────────────────────────────

const fadeVariants = {
  initial: { opacity: 0 },
  animate: { opacity: 1, transition: { duration: 0.2 } },
  exit: { opacity: 0, transition: { duration: 0.15 } },
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface NinjaInterviewOverlayProps {
  onBuild: (refinedPrompt: string) => void
  onSkip: () => void
}

// ── Refined prompt assembly ────────────────────────────────────────────────────

function assembleRefinedPrompt(): string {
  const { originalPrompt, questions, answers } = useInterviewStore.getState()
  const clarifications = questions
    .map((q, i) => (answers[i] ? `- ${q.text}: ${answers[i]}` : null))
    .filter(Boolean)
    .join('\n')
  if (!clarifications) return originalPrompt
  return `${originalPrompt}\n\nAdditional context from interview:\n${clarifications}`
}

// ── Component ─────────────────────────────────────────────────────────────────

export function NinjaInterviewOverlay({ onBuild, onSkip }: NinjaInterviewOverlayProps) {
  const {
    phase,
    understanding,
    questions,
    currentQuestionIndex,
    refinedPrompt,
    errorMessage,
    answerQuestion,
    nextQuestion,
    setRefinedPrompt,
  } = useInterviewStore()

  // When entering 'refining' phase, assemble the refined prompt client-side
  useEffect(() => {
    if (phase === 'refining') {
      const assembled = assembleRefinedPrompt()
      setRefinedPrompt(assembled)
    }
  }, [phase, setRefinedPrompt])

  const handleAnswer = (answer: string) => {
    answerQuestion(currentQuestionIndex, answer)
    nextQuestion()
  }

  return (
    <div className="flex flex-col gap-[16px]">
      {/* Header row: ninja hero + title + skip button (INT-09, INT-11) */}
      <div className="flex items-center gap-[16px]">
        <NinjaHero size={64} className="shrink-0" />
        <div className="flex-1">
          <h3 className="text-[16px] font-semibold text-foreground">Ninja Review</h3>
          <p className="text-[12px] text-muted-foreground">Let me help refine your dashboard prompt</p>
        </div>
        <button
          type="button"
          onClick={onSkip}
          className="flex items-center gap-[4px] text-[13px] text-muted-foreground hover:text-foreground underline transition-colors w-fit shrink-0"
        >
          Skip Interview
        </button>
      </div>

      {/* Content panels — switch on phase */}
      <AnimatePresence mode="wait">
        {phase === 'loading' && (
          <motion.div
            key="loading"
            variants={fadeVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="glass-panel rounded-md p-[32px] flex flex-col items-center gap-[12px]">
              <Loader2 className="h-[24px] w-[24px] animate-spin text-muted-foreground" />
              <p className="text-[14px] text-muted-foreground">Ninja is reviewing your prompt...</p>
            </div>
          </motion.div>
        )}

        {(phase === 'ready' || phase === 'answering') && understanding && (
          <motion.div
            key={`answering-${currentQuestionIndex}`}
            variants={fadeVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="flex flex-col gap-[16px]"
          >
            <UnderstandingCard understanding={understanding} />
            {questions.length > 0 && currentQuestionIndex < questions.length && (
              <ClarifyingQuestionPanel
                key={currentQuestionIndex}
                question={questions[currentQuestionIndex]}
                questionIndex={currentQuestionIndex}
                totalQuestions={questions.length}
                onAnswer={handleAnswer}
              />
            )}
          </motion.div>
        )}

        {phase === 'refining' && understanding && (
          <motion.div
            key="refining"
            variants={fadeVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="flex flex-col gap-[16px]"
          >
            <UnderstandingCard understanding={understanding} />
            <div className="glass-panel rounded-md p-[24px] flex flex-col items-center gap-[10px]">
              <Loader2 className="h-[20px] w-[20px] animate-spin text-muted-foreground" />
              <p className="text-[13px] text-muted-foreground">Assembling refined prompt...</p>
            </div>
          </motion.div>
        )}

        {phase === 'done' && understanding && refinedPrompt !== null && (
          <motion.div
            key="done"
            variants={fadeVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="flex flex-col gap-[16px]"
          >
            <UnderstandingCard understanding={understanding} />
            <RefinedPromptCard
              initialPrompt={refinedPrompt}
              onBuild={onBuild}
            />
          </motion.div>
        )}

        {phase === 'error' && (
          <motion.div
            key="error"
            variants={fadeVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="bg-destructive/10 border border-destructive/40 rounded-md p-[16px] flex flex-col gap-[12px]">
              <p className="text-[14px] text-destructive">
                {errorMessage ?? 'An error occurred during the interview.'}
              </p>
              <button
                type="button"
                onClick={onSkip}
                className="bg-primary text-primary-foreground hover:bg-primary/80 text-[13px] font-semibold px-[16px] py-[8px] rounded-md transition-colors w-fit"
              >
                Try Again
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
