import { useEffect, useMemo, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  endInterview,
  fetchInterviewReport,
  fetchInterviewStatus,
  nextInterview,
  submitInterviewAnswer,
  transcribeAudio,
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
    evidenceSummary: storeEvidenceSummary,
    evidenceVerified: storeEvidenceVerified,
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
  const [isRecording, setIsRecording] = useState(false)
  const [evidenceSummary, setEvidenceSummary] = useState(storeEvidenceSummary || null)
  const [evidenceVerified, setEvidenceVerified] = useState(Boolean(storeEvidenceVerified))
  const mediaRecorderRef = useRef(null)
  const audioChunksRef = useRef([])

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      mediaRecorderRef.current = recorder
      audioChunksRef.current = []

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data)
      }

      recorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' })
        setLoading(true)
        try {
          const result = await transcribeAudio(audioBlob)
          if (result.transcript) {
            setAnswerText((prev) => (prev ? prev + ' ' + result.transcript : result.transcript))
          }
        } catch (err) {
          console.error('Failed to transcribe', err)
        } finally {
          setLoading(false)
        }
        stream.getTracks().forEach((track) => track.stop())
      }

      recorder.start()
      setIsRecording(true)
    } catch (err) {
      console.error('Mic error', err)
      setStatusError('Mic access denied or error.')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current) {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
    }
  }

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
        setEvidenceSummary(status.evidence_summary || storeEvidenceSummary || null)
        setEvidenceVerified(Boolean(status.evidence_verified || storeEvidenceVerified))
      } catch {
        // ignore status bootstrap failure
      }
    }

    loadStatus()
  }, [interviewId, setCurrentQuestion, setInterviewState, storeEvidenceSummary, storeEvidenceVerified])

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
          if (payload.evidence_summary) {
            setEvidenceSummary(payload.evidence_summary)
            setEvidenceVerified(Boolean(payload.evidence_summary.provided))
          }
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
      <div className="mx-auto w-full max-w-3xl px-4 py-10 animate-slide-up relative z-10">
        <div className="panel p-8 text-center flex flex-col items-center">
          <div className="bg-slate-800/50 p-6 rounded-full border border-white/10 mb-4 shadow-inner">
            <svg className="w-10 h-10 text-cyan-400 opacity-80" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight">No Active Session</h2>
          <p className="mt-2 text-slate-400 max-w-sm">There is no active interview running. Return to the dashboard to configure and launch a new agentic hiring workflow.</p>
          <button
            onClick={() => navigate('/dashboard')}
            className="glass-btn-primary mt-6 tracking-wide px-8 py-2.5"
          >
            ← Return to Dashboard
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 animate-fade-in relative z-10">
      <div className="grid gap-6 lg:grid-cols-[280px_1fr_300px] xl:grid-cols-[320px_1fr_320px]">
        {/* LEFT PANEL */}
        <section className="panel p-5 flex flex-col h-full">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-[#a78bfa]">Candidate Snapshot</p>
            <h2 className="mt-1 text-xl font-bold text-white tracking-tight">Resume Intelligence</h2>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto pr-1 custom-scrollbar">
            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Candidate</p>
              <p className="mt-1 text-base font-semibold text-white">{candidateName || 'Candidate'}</p>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5 flex justify-between items-center">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Interview state</p>
                <p className="mt-1 text-sm font-bold text-cyan-400 capitalize">{interviewState}</p>
              </div>
              <div className="h-2 w-2 rounded-full bg-cyan-400 animate-glow-pulse"></div>
            </div>

            <div className={`rounded-2xl border p-4 transition ${evidenceVerified ? 'border-emerald-500/25 bg-emerald-500/10 hover:bg-emerald-500/20' : 'border-white/5 bg-black/20 hover:bg-white/5'}`}>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Proof of Work</p>
              <p className={`mt-1 text-sm font-bold ${evidenceVerified ? 'text-emerald-300' : 'text-slate-300'}`}>
                {evidenceVerified ? 'Evidence Verified' : 'Optional profiles not provided'}
              </p>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Session Timer</p>
              <p className="mt-1 text-2xl font-bold font-mono text-white tracking-tighter">
                {String(Math.floor(elapsedSeconds / 60)).padStart(2, '0')}<span className="text-slate-500 opacity-50">:</span>{String(elapsedSeconds % 60).padStart(2, '0')}
              </p>
            </div>

            <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-4 transition hover:bg-emerald-500/10">
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-400">Proven Strengths</p>
              <ul className="mt-2 space-y-1.5 text-xs font-medium text-emerald-100/80 leading-relaxed">
                {(resumeAnalysis?.genuine_strengths || []).slice(0, 4).map((item) => (
                  <li key={item} className="flex gap-2"><span className="text-emerald-500">•</span> <span>{item}</span></li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-rose-500/20 bg-rose-500/5 p-4 transition hover:bg-rose-500/10">
              <p className="text-xs font-semibold uppercase tracking-wider text-rose-400">Detected Risk Skills</p>
              <ul className="mt-2 space-y-1.5 text-xs font-medium text-rose-100/80 leading-relaxed">
                {(resumeAnalysis?.attack_vectors || []).slice(0, 4).map((item) => (
                  <li key={item} className="flex gap-2"><span className="text-rose-500">•</span> <span>{item}</span></li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400 mb-2">Resume Excerpt</p>
              <p className="max-h-32 overflow-y-auto text-xs font-mono text-slate-300 bg-black/30 p-2 rounded custom-scrollbar">{resumeText || 'No resume text available.'}</p>
            </div>
          </div>
        </section>

        {/* CENTER PANEL */}
        <section className="panel p-6 sm:p-8 flex flex-col justify-between border-cyan-500/20 shadow-[0_0_40px_rgba(6,182,212,0.05)]">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
              <h1 className="text-2xl font-bold text-white tracking-tight">AI Generated Question</h1>
              <span className="rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-slate-300 shadow-inner">{progressLabel}</span>
            </div>

            <div className="mb-6">
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800 shadow-inner">
                <div className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-blue-500 transition-all duration-500 ease-out" style={{ width: `${progressPercent}%` }} />
              </div>
              <div className="mt-2 flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-400">
                <span>Interview Progress</span>
                <span className="text-cyan-400">{progressPercent}%</span>
              </div>
            </div>

            <div className="relative rounded-2xl border border-white/5 bg-black/30 p-6 shadow-inner pointer-events-none select-text">
              <div className="absolute top-0 left-0 w-1 bg-cyan-500 h-full rounded-l-2xl opacity-50"></div>
              <p className="text-[10px] font-bold uppercase tracking-widest text-cyan-400/80 mb-3">Live Question</p>
              <p className="text-lg md:text-xl font-medium leading-relaxed text-white">{question.text}</p>
            </div>

            <div className="mt-6">
              <div className="mb-2 flex items-center justify-between">
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-400">Transcript / Answer</label>
                <button
                  onClick={isRecording ? stopRecording : startRecording}
                  className={`flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-bold uppercase tracking-wider transition-all duration-300 ${isRecording ? 'bg-rose-500 text-white shadow-[0_0_15px_rgba(244,63,94,0.5)] animate-pulse' : 'bg-white/5 border border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
                    }`}
                >
                  <div className={`h-2 w-2 rounded-full ${isRecording ? 'bg-white' : 'bg-rose-400'}`} />
                  {isRecording ? 'Stop Recording' : 'Start Mic'}
                </button>
              </div>
              <textarea
                value={answerText}
                onChange={(event) => setAnswerText(event.target.value)}
                rows={6}
                className="w-full rounded-2xl border border-white/10 bg-black/20 p-4 text-sm md:text-base text-white outline-none transition-all duration-300 placeholder:text-slate-600 focus:border-cyan-500/50 focus:bg-black/40 focus:ring-2 focus:ring-cyan-500/20 custom-scrollbar leading-relaxed"
                placeholder="AI listening... Speak via mic or paste transcript here."
              />
            </div>

            <div className="mt-6 flex flex-wrap gap-4">
              <button
                onClick={submitAnswer}
                disabled={loading || !answerText.trim()}
                className="glass-btn-primary flex-1 py-3 text-base shadow-[0_0_20px_rgba(6,182,212,0.3)] min-w-[200px]"
              >
                {loading ? (
                  <span className="flex justify-center items-center gap-2">
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Evaluating...
                  </span>
                ) : 'Submit Answer to AI'}
              </button>

              <button
                onClick={goNext}
                disabled={!evaluation}
                className="glass-btn py-3 text-base min-w-[200px]"
              >
                {isLast ? 'Finish & Generate Report' : 'Apply AI Decision'}
              </button>
            </div>
            {statusError && <p className="mt-4 text-center text-sm font-medium text-rose-400 bg-rose-500/10 py-2 rounded-xl">{statusError}</p>}
          </div>

          <div className="mt-8 pt-6 border-t border-white/5">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
              <div className="rounded-2xl border border-white/5 bg-black/20 p-4" >
                <p className="text-[10px] font-bold uppercase tracking-widest text-[#a78bfa] mb-3">HR Override</p>
                <div className="flex gap-2">
                  <input
                    value={customQuestion}
                    onChange={(event) => setCustomQuestion(event.target.value)}
                    className="glass-input !py-2"
                    placeholder="Custom question..."
                  />
                  <button
                    onClick={askCustomQuestion}
                    disabled={loading || !customQuestion.trim()}
                    className="glass-btn !py-2 bg-purple-500/20 text-purple-200 border-purple-500/30 hover:bg-purple-500/30"
                  >
                    Ask
                  </button>
                </div>
              </div>

              <div className="rounded-2xl border border-white/5 bg-black/20 p-4 flex flex-col h-full max-h-32">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-2">Previous Answers</p>
                <div className="space-y-2 overflow-y-auto pr-2 custom-scrollbar flex-1">
                  {answers.length === 0 && <p className="text-xs text-slate-500">No answers yet.</p>}
                  {answers.map((item, index) => (
                    <div key={`${item.questionId}-${index}`} className="flex items-start gap-2 border-l-2 border-cyan-500/50 pl-3 py-1">
                      <p className="text-[10px] font-bold text-slate-500 mt-0.5 w-4">#{index + 1}</p>
                      <p className="text-xs text-slate-300/80 line-clamp-2 leading-relaxed">{item.text}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* RIGHT PANEL */}
        <section className="panel p-5 flex flex-col h-full border-cyan-500/10">
          <div className="flex items-center justify-between mb-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-[#2dd4bf]">AI Copilot</p>
            <span className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-wider shadow-inner ${wsConnected ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-300 border border-rose-500/30'}`}>
              <div className={`w-1.5 h-1.5 rounded-full ${wsConnected ? 'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,1)]' : 'bg-rose-400'}`}></div>
              {wsConnected ? 'Live Connection' : 'Offline'}
            </span>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto pr-1 custom-scrollbar">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Understanding</p>
                <p className="mt-1 text-base font-bold text-white capitalize">{understanding || 'pending'}</p>
              </div>
              <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Confidence</p>
                <p className="mt-1 text-base font-bold text-white flex items-end gap-1">
                  {confidenceScore !== null ? confidenceScore.toFixed(2) : '-.--'} <span className="text-xs text-slate-500 mb-0.5">/1.0</span>
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <div className="flex justify-between items-end mb-2">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Evaluation Score</p>
                <span className="text-xl font-bold tracking-tight text-white leading-none">{score ?? 0}<span className="text-slate-500 text-sm">/10</span></span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-slate-800 shadow-inner">
                <div
                  className={`h-full rounded-full shadow-[0_0_10px_currentColor] transition-all duration-700 ease-out ${score >= 7 ? 'bg-emerald-400 text-emerald-400' : score >= 4 ? 'bg-amber-400 text-amber-400' : 'bg-rose-400 text-rose-400'}`}
                  style={{ width: `${Math.max(0, Math.min(100, ((score ?? 0) / 10) * 100))}%` }}
                />
              </div>
            </div>

            {evaluation && (
              <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/5 p-4 transition hover:bg-cyan-500/10">
                <p className="text-[10px] font-bold uppercase tracking-widest text-cyan-400 mb-2">AI Feedback</p>
                <p className="text-sm text-cyan-50/90 leading-relaxed">{evaluation}</p>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-2xl border border-white/5 bg-black/20 p-4">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Session Health</p>
                <p className={`mt-1 text-xs font-bold uppercase tracking-wider ${sessionHealth === 'strong' ? 'text-emerald-400' : sessionHealth === 'risky' ? 'text-rose-400' : 'text-slate-300'}`}>
                  {sessionHealth}
                </p>
              </div>
              <div className="rounded-2xl border border-white/5 bg-black/20 p-4">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Buzzwords</p>
                <p className={`mt-1 text-[10px] font-bold tracking-wider leading-tight uppercase ${buzzwordHeavy ? 'text-amber-400' : 'text-emerald-400'}`}>
                  {buzzwordHeavy ? 'Excessive' : 'Normal'}
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-[#a78bfa]/20 bg-[#a78bfa]/5 p-4 transition hover:bg-[#a78bfa]/10">
              <p className="text-[10px] font-bold uppercase tracking-widest text-[#a78bfa] mb-2">Model Decision: {nextAction}</p>
              <p className="text-xs text-white/80 leading-relaxed italic border-l-2 border-[#a78bfa]/50 pl-2">"{interviewerNudge || 'Awaiting evaluation...'}"</p>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Follow-up Suggestion</p>
              <p className="mt-2 text-sm text-slate-300 italic">{followUpQuestion || 'Awaiting candidate response...'}</p>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5">
              <div className="flex justify-between items-center mb-2">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Skill Coverage Map</p>
                <span className="text-xs font-bold text-emerald-400">{coveragePercent}%</span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-slate-800">
                <div className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-400 transition-all duration-1000" style={{ width: `${coveragePercent}%` }} />
              </div>
              <p className="mt-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                {skillsCovered.length} Covered | {remainingSkills.length} Remaining
              </p>
            </div>
          </div>

            <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/5 p-4 transition hover:bg-cyan-500/10">
              <p className="text-[10px] font-bold uppercase tracking-widest text-cyan-300">Evidence Insights</p>
              <p className="mt-1 text-xs uppercase tracking-wider text-slate-400">
                Confidence: <span className="font-bold text-white">{evidenceSummary?.confidence_level || 'low'}</span>
              </p>
              <div className="mt-3">
                <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-300">Verified Strengths</p>
                <ul className="mt-1 space-y-1 text-xs text-slate-200">
                  {(evidenceSummary?.verified_strengths || []).slice(0, 3).map((item) => (
                    <li key={item}>- {item}</li>
                  ))}
                  {!(evidenceSummary?.verified_strengths || []).length && <li>- No external strengths verified yet.</li>}
                </ul>
              </div>
              <div className="mt-3">
                <p className="text-[10px] font-bold uppercase tracking-widest text-rose-300">Suspicious Claims</p>
                <ul className="mt-1 space-y-1 text-xs text-slate-200">
                  {(evidenceSummary?.suspicious_claims || []).slice(0, 3).map((item) => (
                    <li key={item}>- {item}</li>
                  ))}
                  {!(evidenceSummary?.suspicious_claims || []).length && <li>- No claim contradictions detected.</li>}
                </ul>
              </div>
            </div>

          <div className="mt-4 pt-4 border-t border-white/5">
            <button
              onClick={() => setAutonomousMode((value) => !value)}
              className={`glass-btn w-full text-xs font-bold uppercase tracking-wider py-3 ${!autonomousMode ? 'bg-amber-500/20 text-amber-200 border-amber-500/30' : ''}`}
            >
              Mode: {autonomousMode ? '🤖 Autonomous AI' : '🖐️ Manual Control'}
            </button>
          </div>
        </section>
      </div>
    </div>
  )
}

export default InterviewPage

