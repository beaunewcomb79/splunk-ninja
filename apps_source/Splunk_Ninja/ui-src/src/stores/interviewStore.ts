import { create } from 'zustand'

export type InterviewPhase = 'idle' | 'loading' | 'ready' | 'answering' | 'refining' | 'done' | 'error'

export interface InterviewQuestion {
  text: string
  options: string[]
  allows_free_text: boolean
}

export interface UnderstandingSection {
  data_sources: string[]
  visualizations: string[]
  layout: string[]
  filters: string[]
}

export interface InterviewState {
  phase: InterviewPhase
  understanding: UnderstandingSection | null
  questions: InterviewQuestion[]
  answers: Record<number, string>       // keyed by question index
  currentQuestionIndex: number          // which question is currently shown (one at a time)
  refinedPrompt: string | null          // final refined prompt text from gateway or assembled
  originalPrompt: string               // the raw prompt from the wizard, preserved for Skip
  originalArgs: string                 // the full args string (prompt + --project X --theme Y)
  errorMessage: string | null

  // Actions
  startInterview: (originalPrompt: string, originalArgs: string) => void
  setResponse: (understanding: UnderstandingSection, questions: InterviewQuestion[]) => void
  answerQuestion: (index: number, answer: string) => void
  nextQuestion: () => void
  setRefinedPrompt: (prompt: string) => void
  setError: (message: string) => void
  reset: () => void
}

const INITIAL_STATE = {
  phase: 'idle' as InterviewPhase,
  understanding: null as UnderstandingSection | null,
  questions: [] as InterviewQuestion[],
  answers: {} as Record<number, string>,
  currentQuestionIndex: 0,
  refinedPrompt: null as string | null,
  originalPrompt: '',
  originalArgs: '',
  errorMessage: null as string | null,
}

export const useInterviewStore = create<InterviewState>((set) => ({
  ...INITIAL_STATE,

  startInterview: (originalPrompt, originalArgs) =>
    set({
      phase: 'loading',
      originalPrompt,
      originalArgs,
      understanding: null,
      questions: [],
      answers: {},
      currentQuestionIndex: 0,
      refinedPrompt: null,
      errorMessage: null,
    }),

  setResponse: (understanding, questions) =>
    set({
      understanding,
      questions,
      // If no questions, AI understood perfectly — skip straight to refining
      phase: questions.length > 0 ? 'ready' : 'refining',
    }),

  answerQuestion: (index, answer) =>
    set((state) => ({
      answers: { ...state.answers, [index]: answer },
    })),

  nextQuestion: () =>
    set((state) => {
      const next = state.currentQuestionIndex + 1
      return {
        currentQuestionIndex: next,
        phase: next >= state.questions.length ? 'refining' : 'answering',
      }
    }),

  setRefinedPrompt: (prompt) =>
    set({ refinedPrompt: prompt, phase: 'done' }),

  setError: (message) =>
    set({ errorMessage: message, phase: 'error' }),

  reset: () => set({ ...INITIAL_STATE }),
}))
