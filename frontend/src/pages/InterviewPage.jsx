import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  endInterview,
  fetchInterviewReport,
  fetchInterviewStatus,
  nextInterview,
  submitInterviewAnswer,
} from '../services/api'
import { useInterviewStore } from '../store/interviewStore'

function InterviewPage() {
  const navigate = useNavigate()
  const {
    interviewId,
    questions,
    currentIndex,
    addAnswer,
    nextQuestion,
    setFinalReport,
    setCurrentQuestion,
    insertQuestionAfterCurrent,
    resumeAnalysis,
    interviewState,
    setInterviewState,
    sessionStartedAt,
    answers,
    resumeText,
    candidateName,
  } = useInterviewStore()

  const [answerText, setAnswerText] = useState('')
  const [evaluation, setEvaluation] = useState('')
  const [score, setScore] = useState(null)
  const [understanding, setUnderstanding] = useState('')
  const [buzzwordHeavy, setBuzzwordHeavy] = useState(false)
  const [confidenceScore, setConfidenceScore] = useState(null)
  const [followUpQuestion, setFollowUpQuestion] = useState('')
  const [nextAction, setNextAction] = useState('next_question')
  const [loading, setLoading] = useState(false)
  const [statusError, setStatusError] = useState('')
  const [skillsCovered, setSkillsCovered] = useState([])
  const [remainingSkills, setRemainingSkills] = useState([])
  const [coveragePercent, setCoveragePercent] = useState(0)
  const [sessionHealth, setSessionHealth] = useState('stable')
  const [wsConnected, setWsConnected] = useState(false)
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [autonomousMode, setAutonomousMode] = useState(true)
  const [customQuestion, setCustomQuestion] = useState('')
  const [interviewerNudge, setInterviewerNudge] = useState('')

  const question = questions[currentIndex]
  const isLast = currentIndex >= questions.length - 1

  const progressLabel = useMemo(
    () => `Question ${Math.min(currentIndex + 1, questions.length)} of ${questions.length}`,
    [currentIndex, questions.length],
  )

  const progressPercent = useMemo(() => {
    if (!questions.length) return 0
    return Math.round((Math.min(currentIndex + 1, questions.length) / questions.length) * 100)
  }, [currentIndex, questions.length])

  useEffect(() => {
    if (!sessionStartedAt) return
    const timer = setInterval(() => {
      setElapsedSeconds(Math.max(0, Math.floor((Date.now() - sessionStartedAt) / 1000)))
    }, 1000)
    return () => clearInterval(timer)
  }, [sessionStartedAt])

  useEffect(() => {
    if (!interviewId) return

    const loadStatus = async () => {
      try {
        const status = await fetchInterviewStatus(interviewId)
        setInterviewState(status.status || 'active')
        if (status.current_question) {
          setCurrentQuestion(status.current_question)
        }
        setSkillsCovered(Array.isArray(status.skills_covered) ? status.skills_covered : [])
      } catch {
        // ignore status bootstrap failure
      }
    }

    loadStatus()
  }, [interviewId, setCurrentQuestion, setInterviewState])

  useEffect(() => {
    if (!interviewId) return

    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const host = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/^https?:\/\//, '')
    const socket = new WebSocket(`${protocol}://${host}/interviews/${interviewId}/live`)

    socket.onopen = () => {
      setWsConnected(true)
      socket.send('ping')
    }

    socket.onclose = () => setWsConnected(false)

    socket.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data)
        if (payload.type === 'ai_update') {
          const ev = payload.evaluation || {}
          const follow = payload.follow_up || {}
          const move = payload.next_move || {}
          const voice = payload.voice_confidence || {}
          const skills = payload.skills || {}
          const scoreData = payload.scores || {}

          setEvaluation(ev.feedback || '')
          setScore(ev.score ?? null)
          setUnderstanding(ev.understanding_level || '')
          setBuzzwordHeavy(Boolean(ev.buzzword_heavy))
          setFollowUpQuestion(follow.follow_up_question || '')
          setNextAction(move.next_move || 'next_question')
          setInterviewerNudge(move.reason || '')
          setConfidenceScore(voice.confidence_score ?? null)
          setSkillsCovered(Array.isArray(skills.covered) ? skills.covered : [])
          setRemainingSkills(Array.isArray(skills.remaining) ? skills.remaining : [])
          setCoveragePercent(scoreData.coverage_percent ?? 0)
          setSessionHealth(payload.session_health || 'stable')
          setInterviewState(payload.interview_state || interviewState)
        }

        if (payload.type === 'interview_completed') {
          setInterviewState('completed')
        }
      } catch {
        // ignore malformed ws payloads
      }
    }

    return () => socket.close()
  }, [interviewId, interviewState, setInterviewState])

  const submitAnswer = async () => {
    if (!interviewId || !question || !answerText.trim()) {
      return
    }

    setLoading(true)
    setStatusError('')
    try {
      const aiUpdate = await submitInterviewAnswer(interviewId, {
        question: question.text,
        candidate_answer: answerText,
      })

      const evaluationPayload = aiUpdate.evaluation || {}
      const followUpPayload = aiUpdate.follow_up || {}
      const movePayload = aiUpdate.next_move || {}

      addAnswer({
        questionId: question.id,
        text: answerText,
        evaluation: evaluationPayload.feedback,
        score: evaluationPayload.score,
        understanding: evaluationPayload.understanding_level,
      })
      setEvaluation(evaluationPayload.feedback || 'No feedback generated.')
      setScore(evaluationPayload.score ?? null)
      setUnderstanding(evaluationPayload.understanding_level ?? '')
      setBuzzwordHeavy(Boolean(evaluationPayload.buzzword_heavy))
      setFollowUpQuestion(followUpPayload.follow_up_question ?? '')
      setNextAction(movePayload.next_move ?? 'next_question')
      setInterviewerNudge(movePayload.reason ?? '')
      setConfidenceScore(aiUpdate.voice_confidence?.confidence_score ?? null)
      setSkillsCovered(Array.isArray(aiUpdate.skills?.covered) ? aiUpdate.skills.covered : [])
      setRemainingSkills(Array.isArray(aiUpdate.skills?.remaining) ? aiUpdate.skills.remaining : [])
      setCoveragePercent(aiUpdate.scores?.coverage_percent ?? 0)
      setSessionHealth(aiUpdate.session_health ?? 'stable')

      if (autonomousMode) {
        const modelDecision = movePayload.next_move ?? 'next_question'
        await executeOrchestratorDecision(modelDecision)
      }
    } catch (error) {
      setStatusError(error?.response?.data?.detail || 'Failed to evaluate answer.')
    } finally {
      setLoading(false)
    }
  }

  const executeOrchestratorDecision = async (decisionHint = nextAction) => {
    if (!interviewId) {
      return
    }

    setLoading(true)
    setStatusError('')
    try {
      if (decisionHint === 'close_interview') {
        await endInterview(interviewId, 'Interview completed by orchestrator decision')
        const report = await fetchInterviewReport(interviewId)
        setFinalReport(report)
        setInterviewState('completed')
        navigate('/report')
        return
      }

      const decision = decisionHint === 'follow_up' || decisionHint === 'stress_test' ? 'accept' : 'skip'
      const nextResult = await nextInterview(interviewId, decision)

      if (nextResult.status === 'completed' || isLast) {
        await endInterview(interviewId, 'Interview completed from UI flow')
        const report = await fetchInterviewReport(interviewId)
        setFinalReport(report)
        setInterviewState('completed')
        navigate('/report')
        return
      }

      if (nextResult.next_question) {
        insertQuestionAfterCurrent(nextResult.next_question)
      }

      nextQuestion()
      setAnswerText('')
    } catch (error) {
      setStatusError(error?.response?.data?.detail || 'Failed to move to next question.')
    } finally {
      setLoading(false)
    }
  }

  const goNext = async () => {
    await executeOrchestratorDecision(nextAction)
  }

  const askCustomQuestion = async () => {
    if (!interviewId || !customQuestion.trim()) return
    setLoading(true)
    setStatusError('')
    try {
      const nextResult = await nextInterview(interviewId, 'custom', customQuestion)
      if (nextResult.status === 'completed') {
        await endInterview(interviewId, 'Interview completed after custom question path')
        const report = await fetchInterviewReport(interviewId)
        setFinalReport(report)
        setInterviewState('completed')
        navigate('/report')
        return
      }

      if (nextResult.next_question) {
        insertQuestionAfterCurrent(nextResult.next_question)
      }
      nextQuestion()
      setCustomQuestion('')
      setAnswerText('')
    } catch (error) {
      setStatusError(error?.response?.data?.detail || 'Failed to submit custom question.')
    } finally {
      setLoading(false)
    }
  }

  if (!interviewId || !question) {
    return (
      <div className="mx-auto w-full max-w-3xl px-4 py-10">
        <div className="panel p-6">
          <p className="text-slate-200">No active interview session. Start from dashboard.</p>
          <button
            onClick={() => navigate('/dashboard')}
            className="mt-4 rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8">
      <div className="grid gap-4 lg:grid-cols-[1fr_1.3fr_1fr]">
        <section className="panel p-4">
          <p className="text-xs uppercase tracking-wide text-slate-400">Candidate Snapshot</p>
          <h2 className="mt-2 text-lg font-semibold text-white">Resume Intelligence</h2>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Candidate</p>
            <p className="mt-1 text-sm font-medium text-white">{candidateName || 'Candidate'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Interview state</p>
            <p className="mt-1 text-sm font-medium text-cyan-300 capitalize">{interviewState}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Session timer</p>
            <p className="mt-1 text-sm font-medium text-white">
              {String(Math.floor(elapsedSeconds / 60)).padStart(2, '0')}:{String(elapsedSeconds % 60).padStart(2, '0')}
            </p>
          </div>

          <div className="mt-3">
            <p className="text-xs text-slate-400">Proven strengths</p>
            <ul className="mt-1 space-y-1 text-sm text-slate-200">
              {(resumeAnalysis?.genuine_strengths || []).slice(0, 4).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="mt-3">
            <p className="text-xs text-slate-400">Detected risk skills</p>
            <ul className="mt-1 space-y-1 text-sm text-amber-200">
              {(resumeAnalysis?.attack_vectors || []).slice(0, 4).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Resume excerpt</p>
            <p className="mt-1 max-h-36 overflow-y-auto text-sm text-slate-200">{resumeText || 'No resume text available.'}</p>
          </div>
        </section>

        <section className="panel p-6">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-semibold text-white">AI Generated Next Question</h1>
            <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-medium text-slate-300">{progressLabel}</span>
          </div>

          <div className="mt-3">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-700">
              <div className="h-full rounded-full bg-cyan-500 transition-all" style={{ width: `${progressPercent}%` }} />
            </div>
            <div className="mt-1 flex items-center justify-between text-xs text-slate-400">
              <span>Interview Progress</span>
              <span>{progressPercent}%</span>
            </div>
          </div>

          <div className="mt-6 rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <p className="text-sm uppercase tracking-wide text-slate-400">Current Question</p>
            <p className="mt-2 leading-7 text-white">{question.text}</p>
          </div>

          <div className="mt-4">
            <label className="mb-1 block text-sm text-slate-300">Transcript / Candidate Answer</label>
            <textarea
              value={answerText}
              onChange={(event) => setAnswerText(event.target.value)}
              rows={6}
              className="w-full rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2 text-white outline-none transition focus:border-cyan-500"
              placeholder="AI listening... paste transcript or type answer"
            />
          </div>

          <div className="mt-4 flex gap-3">
            <button
              onClick={submitAnswer}
              disabled={loading || !answerText.trim()}
              className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white transition disabled:opacity-50"
            >
              {loading ? 'AI evaluating response...' : 'Submit Answer to AI'}
            </button>

            <button
              onClick={goNext}
              disabled={!evaluation}
              className="rounded-lg border border-slate-600 px-4 py-2 text-sm font-medium text-slate-200 disabled:opacity-50"
            >
              {isLast ? 'Finish & Generate Report' : 'Apply Orchestrator Decision'}
            </button>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">HR override question</p>
            <div className="mt-2 flex gap-2">
              <input
                value={customQuestion}
                onChange={(event) => setCustomQuestion(event.target.value)}
                className="flex-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
                placeholder="Type your own question and override AI suggestion"
              />
              <button
                onClick={askCustomQuestion}
                disabled={loading || !customQuestion.trim()}
                className="rounded-lg border border-slate-600 px-3 py-2 text-sm font-medium text-slate-200 disabled:opacity-50"
              >
                Ask Custom
              </button>
            </div>
          </div>

          {statusError && <p className="mt-3 text-sm font-medium text-rose-400">{statusError}</p>}

          <div className="mt-6 rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <p className="text-sm uppercase tracking-wide text-slate-400">Previous Answers</p>
            <div className="mt-2 max-h-52 space-y-2 overflow-y-auto pr-1">
              {answers.length === 0 && <p className="text-sm text-slate-400">No answers yet.</p>}
              {answers.map((item, index) => (
                <div key={`${item.questionId}-${index}`} className="rounded-md border border-slate-700 bg-slate-800 px-3 py-2">
                  <p className="text-xs text-slate-400">Answer {index + 1}</p>
                  <p className="mt-1 text-sm text-slate-200 line-clamp-2">{item.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="panel p-4">
          <div className="flex items-center justify-between">
            <p className="text-xs uppercase tracking-wide text-slate-400">AI Copilot</p>
            <span className={`rounded-full px-2 py-1 text-xs ${wsConnected ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
              {wsConnected ? 'live' : 'offline'}
            </span>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Understanding level</p>
            <p className="mt-1 text-sm font-medium text-white capitalize">{understanding || 'pending'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Score bar</p>
            <div className="mt-2 h-2 w-full rounded-full bg-slate-700">
              <div
                className="h-2 rounded-full bg-cyan-500"
                style={{ width: `${Math.max(0, Math.min(100, ((score ?? 0) / 10) * 100))}%` }}
              />
            </div>
            <p className="mt-1 text-sm text-slate-200">{score ?? 0}/10</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Buzzword alert</p>
            <p className={`mt-1 text-sm font-medium ${buzzwordHeavy ? 'text-amber-300' : 'text-emerald-300'}`}>
              {buzzwordHeavy ? 'High buzzword usage detected' : 'No major buzzword inflation'}
            </p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Confidence indicator</p>
            <p className="mt-1 text-sm text-slate-200">{confidenceScore !== null ? confidenceScore.toFixed(2) : 'pending'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Suggested follow-up</p>
            <p className="mt-1 text-sm text-slate-200">{followUpQuestion || 'No follow-up generated yet.'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Orchestrator decision</p>
            <p className="mt-1 text-sm font-medium text-cyan-300">{nextAction}</p>
            <p className="mt-1 text-xs text-slate-400">Mode: {autonomousMode ? 'autonomous' : 'manual'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Interviewer nudge</p>
            <p className="mt-1 text-sm text-slate-200">{interviewerNudge || 'Nudge appears after each evaluated answer.'}</p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Skill coverage heatmap</p>
            <div className="mt-2 h-2 w-full rounded-full bg-slate-700">
              <div className="h-2 rounded-full bg-emerald-400" style={{ width: `${coveragePercent}%` }} />
            </div>
            <p className="mt-1 text-xs text-slate-300">
              {coveragePercent}% coverage • {skillsCovered.length} covered / {remainingSkills.length} remaining
            </p>
          </div>

          <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
            <p className="text-xs text-slate-400">Session health indicator</p>
            <p
              className={`mt-1 text-sm font-medium ${
                sessionHealth === 'strong' ? 'text-emerald-300' : sessionHealth === 'risky' ? 'text-rose-300' : 'text-slate-200'
              }`}
            >
              {sessionHealth}
            </p>
          </div>

          {evaluation && (
            <div className="mt-3 rounded-lg border border-slate-700 bg-slate-900/70 p-3">
              <p className="text-xs text-slate-400">Evaluation reasoning</p>
              <p className="mt-1 text-sm text-slate-200">{evaluation}</p>
            </div>
          )}

          <button
            onClick={() => setAutonomousMode((value) => !value)}
            className="mt-3 w-full rounded-lg border border-slate-600 px-3 py-2 text-sm font-medium text-slate-200"
          >
            {autonomousMode ? 'Switch to Manual Control' : 'Switch to Autonomous Control'}
          </button>
        </section>
      </div>
    </div>
  )
}

export default InterviewPage
