import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  analyzeResume,
  fetchCompanyConfig,
  fetchAnalyticsDashboard,
  fetchCollegeROI,
  generateQuestions,
  saveCompanyConfig,
  startInterview,
  uploadResume,
  uploadResumePdf,
} from '../services/api'
import { useInterviewStore } from '../store/interviewStore'

function DashboardPage() {
  const navigate = useNavigate()
  const user = useInterviewStore((state) => state.user)
  const resetInterview = useInterviewStore((state) => state.resetInterview)
  const setRoleInStore = useInterviewStore((state) => state.setRole)
  const setInterviewSession = useInterviewStore((state) => state.setInterviewSession)
  const setScreeningDecision = useInterviewStore((state) => state.setScreeningDecision)
  const finalReport = useInterviewStore((state) => state.finalReport)
  const [roiTargets, setRoiTargets] = useState([])
  const [analytics, setAnalytics] = useState(null)
  const [role, setRole] = useState('Backend Engineer')
  const [resumeText, setResumeText] = useState(
    'Built FastAPI APIs, optimized SQL queries, handled production incidents, and improved p95 latency in distributed services.',
  )
  const [loadingStart, setLoadingStart] = useState(false)
  const [startError, setStartError] = useState('')
  const [pipelineStage, setPipelineStage] = useState('idle')
  const [candidateName, setCandidateName] = useState(user?.name || 'Candidate')
  const [candidateEmail, setCandidateEmail] = useState(user?.email || 'candidate@example.com')
  const [resumeFile, setResumeFile] = useState(null)
  const [setupSaved, setSetupSaved] = useState(false)
  const [savingSetup, setSavingSetup] = useState(false)
  const [setupError, setSetupError] = useState('')
  const [analysisPreview, setAnalysisPreview] = useState(null)
  const [companySetup, setCompanySetup] = useState({
    role_title: 'Backend Engineer',
    role_requirements: 'Design scalable backend systems\nDebug production incidents\nExplain architecture trade-offs',
    must_have_skills: 'FastAPI, SQL, System Design',
    dealbreakers: 'Cannot explain debugging strategy',
    proof_expectations: 'Specific metrics in projects\nProduction examples over tutorial examples',
    nice_to_have: 'Kubernetes, Observability',
    resume_threshold: 4,
  })

  const asList = (value, separator = /\n|,/) =>
    String(value || '')
      .split(separator)
      .map((item) => item.trim())
      .filter(Boolean)

  const buildRequirementsFromSetup = () => {
    return {
      role_title: companySetup.role_title?.trim() || role,
      role_requirements: asList(companySetup.role_requirements, /\n/),
      must_have_skills: asList(companySetup.must_have_skills, /,|\n/),
      dealbreakers: asList(companySetup.dealbreakers, /\n/),
      proof_expectations: asList(companySetup.proof_expectations, /\n/),
      nice_to_have: asList(companySetup.nice_to_have, /,|\n/),
      evaluation_weights: { resume_threshold: Number(companySetup.resume_threshold) || 4 },
    }
  }

  const saveSetup = async () => {
    setSavingSetup(true)
    setSetupError('')
    try {
      await saveCompanyConfig(buildRequirementsFromSetup())
      setSetupSaved(true)
    } catch (error) {
      setSetupSaved(false)
      setSetupError(error?.response?.data?.detail || 'Failed to save company setup.')
    } finally {
      setSavingSetup(false)
    }
  }

  const startInterviewFlow = async () => {
    if (!role.trim() || !candidateName.trim() || !candidateEmail.trim()) {
      setStartError('Role, candidate name, and candidate email are required.')
      return
    }

    if (!resumeFile && !resumeText.trim()) {
      setStartError('Upload a resume PDF or paste resume text to start interview.')
      return
    }

    setLoadingStart(true)
    setStartError('')
    resetInterview()
    setRoleInStore(role)

    try {
      setPipelineStage('analyzing_resume')
      const companyRequirements = buildRequirementsFromSetup()

      if (!setupSaved) {
        await saveCompanyConfig(companyRequirements)
        setSetupSaved(true)
      }

      let uploaded
      if (resumeFile) {
        uploaded = await uploadResumePdf({
          name: candidateName,
          email: candidateEmail,
          role,
          resumeFile,
        })
      } else {
        uploaded = await uploadResume({
          name: candidateName,
          email: candidateEmail,
          resume_text: resumeText,
          role,
        })
      }

      const extractedResumeText = uploaded.resume_text || resumeText

      const analyzed = await analyzeResume({
        candidate_id: uploaded.candidate_id,
        resume_text: extractedResumeText,
        role,
      })
      setAnalysisPreview(analyzed.resume_analysis_json || null)

      setScreeningDecision(analyzed.screening_decision)
      if (analyzed.screening_decision === 'reject') {
        setStartError('Candidate screened out by ResumeAgent. Review attack vectors and reject/hold.')
        setPipelineStage('screen_rejected')
        setLoadingStart(false)
        return
      }

      setPipelineStage('generating_strategy')
      const generated = await generateQuestions({
        candidate_id: uploaded.candidate_id,
        role,
        duration_minutes: 45,
      })

      setPipelineStage('orchestrating_session')
      await startInterview({
        candidate_id: uploaded.candidate_id,
        role,
        duration_minutes: 45,
        interview_id: generated.interview_id,
      })

      setInterviewSession({
        candidateId: uploaded.candidate_id,
        interviewId: generated.interview_id,
        questions: generated.questions || [],
        role,
        resumeAnalysis: analyzed.resume_analysis_json,
        resumeText: extractedResumeText,
        candidateName,
      })

      setPipelineStage('ai_running_interview')
      navigate('/interview')
    } catch (error) {
      setStartError(error?.response?.data?.detail || 'Failed to start agent pipeline. Try again.')
      setPipelineStage('idle')
    } finally {
      setLoadingStart(false)
    }
  }

  useEffect(() => {
    const loadROI = async () => {
      const data = await fetchCollegeROI()
      setRoiTargets(data)
    }

    const loadAnalytics = async () => {
      try {
        const data = await fetchAnalyticsDashboard()
        setAnalytics(data)
      } catch {
        setAnalytics(null)
      }
    }

    const loadCompanySetup = async () => {
      try {
        const data = await fetchCompanyConfig()
        const config = data?.company_requirements || {}
        const roleTitle = config.role_title || role
        setCompanySetup((current) => ({
          ...current,
          role_title: roleTitle,
          role_requirements: (config.role_requirements || []).join('\n'),
          must_have_skills: (config.must_have_skills || []).join(', '),
          dealbreakers: (config.dealbreakers || []).join('\n'),
          proof_expectations: (config.proof_expectations || []).join('\n'),
          nice_to_have: (config.nice_to_have || []).join(', '),
          resume_threshold: config?.evaluation_weights?.resume_threshold ?? 4,
        }))
        if (Array.isArray(config.role_requirements) && config.role_requirements.length) {
          setSetupSaved(true)
        }
      } catch {
        setSetupSaved(false)
      }
    }

    loadROI()
    loadAnalytics()
    loadCompanySetup()
  }, [role])

  const stageLabelMap = {
    idle: 'Standby',
    analyzing_resume: 'AI analyzing resume',
    generating_strategy: 'AI generating strategy',
    orchestrating_session: 'AI orchestrating session',
    ai_running_interview: 'AI running interview',
    screen_rejected: 'Candidate screened out',
  }

  const systemStatus = analytics?.system_status || 'warming_up'

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10">
      <div className="panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-white">InterviewAI Autonomous Hiring Control Room</h1>
            <p className="mt-1 text-slate-300">Welcome, {user?.name}. AI agents are orchestrating the hiring pipeline.</p>
          </div>
          <span className="rounded-full bg-cyan-500/20 px-3 py-1 text-xs font-semibold text-cyan-300">
            System: {systemStatus}
          </span>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Autonomy State</p>
            <p className="text-sm font-semibold text-cyan-300">{stageLabelMap[pipelineStage]}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Average Candidate Score</p>
            <p className="text-sm font-semibold text-white">{analytics?.average_overall_score ?? 0}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Completed Interviews</p>
            <p className="text-sm font-semibold text-white">{analytics?.completed_interviews ?? 0}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Last Hire Signal</p>
            <p className="text-sm font-semibold text-white">
              {analytics?.recent_hire_decisions?.[0]?.hire_signal || 'N/A'}
            </p>
          </div>
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Before Interview
            </p>
            <h2 className="mt-2 text-lg font-medium text-white">One-Time Company Setup</h2>
            <p className="mt-2 text-sm text-slate-300">
              Configure role requirements once. This calibrates all agents for every interview.
            </p>
            <div className="mt-3 space-y-2">
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Role Title</label>
              <input
                value={companySetup.role_title}
                onChange={(event) => setCompanySetup((current) => ({ ...current, role_title: event.target.value }))}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Required Skills</label>
              <input
                value={companySetup.must_have_skills}
                onChange={(event) => setCompanySetup((current) => ({ ...current, must_have_skills: event.target.value }))}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
                placeholder="FastAPI, SQL, Redis"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Dealbreakers</label>
              <textarea
                value={companySetup.dealbreakers}
                onChange={(event) => setCompanySetup((current) => ({ ...current, dealbreakers: event.target.value }))}
                rows={2}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
              <button
                onClick={saveSetup}
                disabled={savingSetup}
                className="w-full rounded-lg border border-slate-600 px-4 py-2 text-sm font-medium text-slate-100 transition hover:border-cyan-500 disabled:opacity-50"
              >
                {savingSetup ? 'Saving setup...' : setupSaved ? 'Update Company Setup' : 'Save Company Setup'}
              </button>
              {setupError && <p className="text-xs text-rose-400">{setupError}</p>}
            </div>
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              During Interview
            </p>
            <h2 className="mt-2 text-lg font-medium text-white">Autonomous Interview Orchestrator</h2>
            <p className="mt-2 text-sm text-slate-300">
              Resume input is here. Upload candidate PDF (preferred) or paste text, then click Start Interview.
            </p>
            <div className="mt-3 space-y-2">
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Candidate Name</label>
              <input
                value={candidateName}
                onChange={(event) => setCandidateName(event.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Candidate Email</label>
              <input
                value={candidateEmail}
                onChange={(event) => setCandidateEmail(event.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Target Role</label>
              <input
                value={role}
                onChange={(event) => setRole(event.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
                placeholder="Role (e.g. Backend Engineer)"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Resume PDF</label>
              <input
                type="file"
                accept="application/pdf"
                onChange={(event) => setResumeFile(event.target.files?.[0] || null)}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500"
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-slate-400">Candidate Resume</label>
              <textarea
                value={resumeText}
                onChange={(event) => setResumeText(event.target.value)}
                rows={4}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
                placeholder="Fallback input: paste resume text when PDF is unavailable"
              />
            </div>
            <button
              onClick={startInterviewFlow}
              disabled={loadingStart}
              className="mt-4 rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-cyan-500 disabled:opacity-50"
            >
              {loadingStart ? 'Launching autonomous hiring pipeline...' : 'Start Interview'}
            </button>
            {startError && <p className="mt-2 text-xs font-medium text-rose-400">{startError}</p>}
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              After Interviews
            </p>
            <h2 className="mt-2 text-lg font-medium text-white">Session Analyst + ROI Intelligence</h2>
            <p className="mt-2 text-sm text-slate-300">
              Suggests which campuses to visit next semester based on hiring outcome ROI.
            </p>
            {finalReport && (
              <div className="mt-3 rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-300">
                Last Report: {finalReport.hire_signal || 'Generated'} • Score {finalReport.overall_score ?? 'N/A'}
              </div>
            )}
            {analysisPreview && (
              <div className="mt-3 rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-300">
                ResumeAgent attack vectors: {(analysisPreview.attack_vectors || []).slice(0, 2).join(' • ') || 'Pending'}
              </div>
            )}
            <div className="mt-3 space-y-2">
              {roiTargets.length === 0 && (
                <div className="rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-300">
                  Loading ROI targets...
                </div>
              )}
              {roiTargets.slice(0, 2).map((target) => (
                <div key={target.college} className="rounded-md border border-slate-700 bg-slate-800 px-3 py-2">
                  <p className="text-sm font-medium text-white">
                    {target.college} • ROI {target.roi_score}
                  </p>
                  <p className="mt-1 text-xs text-slate-300">{target.reason}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-6 rounded-xl border border-slate-700 bg-slate-900/70 p-4">
          <p className="text-sm font-semibold text-white">Autonomous Pipeline Steps</p>
          <div className="mt-2 grid gap-2 sm:grid-cols-5">
            {[
              'Analyzing resume',
              'Generating strategy',
              'Evaluating depth',
              'Orchestrating next move',
              'Generating hire signal',
            ].map((step) => (
              <div key={step} className="rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-300">
                {step}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default DashboardPage