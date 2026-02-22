import { create } from 'zustand'

export const useInterviewStore = create((set) => ({
  user: null,
  candidateId: null,
  interviewId: null,
  role: 'Backend Engineer',
  questions: [],
  currentIndex: 0,
  answers: [],
  screeningDecision: null,
  resumeAnalysis: null,
  evidenceSummary: null,
  evidenceVerified: false,
  resumeText: '',
  candidateName: '',
  interviewState: 'idle',
  sessionStartedAt: null,
  finalReport: null,
  setUser: (user) => set({ user }),
  setRole: (role) => set({ role }),
  setInterviewSession: ({ candidateId, interviewId, questions, role, resumeAnalysis, evidenceSummary, evidenceVerified, resumeText, candidateName }) =>
    set({
      candidateId,
      interviewId,
      questions,
      role,
      resumeAnalysis,
      evidenceSummary: evidenceSummary || null,
      evidenceVerified: Boolean(evidenceVerified),
      resumeText: resumeText || '',
      candidateName: candidateName || '',
      currentIndex: 0,
      answers: [],
      interviewState: 'active',
      sessionStartedAt: Date.now(),
      finalReport: null,
    }),
  setScreeningDecision: (screeningDecision) => set({ screeningDecision }),
  setFinalReport: (finalReport) => set({ finalReport }),
  setInterviewState: (interviewState) => set({ interviewState }),
  setCurrentQuestion: (question) =>
    set((state) => {
      const index = state.questions.findIndex((item) => item.text === question?.text)
      if (index === -1 || !question) {
        return state
      }
      return { currentIndex: index }
    }),
  insertQuestionAfterCurrent: (question) =>
    set((state) => {
      if (!question?.text) {
        return state
      }
      const normalizedText = question.text.trim().toLowerCase()
      if (state.questions.some((item) => (item.text || '').trim().toLowerCase() === normalizedText)) {
        return state
      }
      const updated = [...state.questions]
      updated.splice(state.currentIndex + 1, 0, {
        id: question.id ?? null,
        text: question.text,
      })
      return { questions: updated }
    }),
  addAnswer: (answer) => set((state) => ({ answers: [...state.answers, answer] })),
  nextQuestion: () =>
    set((state) => ({
      currentIndex: Math.min(state.currentIndex + 1, state.questions.length - 1),
    })),
  resetInterview: () =>
    set({
      candidateId: null,
      interviewId: null,
      questions: [],
      currentIndex: 0,
      answers: [],
      screeningDecision: null,
      resumeAnalysis: null,
      evidenceSummary: null,
      evidenceVerified: false,
      resumeText: '',
      candidateName: '',
      interviewState: 'idle',
      sessionStartedAt: null,
      finalReport: null,
    }),
}))
