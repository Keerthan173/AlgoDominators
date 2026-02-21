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
    <div className="mx-auto w-full max-w-6xl px-4 py-10 animate-fade-in relative z-10">
      <div className="panel p-8">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-6 mb-6">
          <div>
            <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent">InterviewAI Autonomous Hiring Control Room</h1>
            <p className="mt-2 text-slate-400 font-medium tracking-wide">Welcome, {user?.name}. AI agents are orchestrating the hiring pipeline.</p>
          </div>
          <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-4 py-1.5 text-sm font-semibold text-cyan-300 shadow-[0_0_15px_rgba(6,182,212,0.2)]">
            System: {systemStatus}
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-4 lg:gap-6">
          <div className="group rounded-2xl border border-white/5 bg-white/5 px-5 py-4 transition hover:bg-white/10 hover:shadow-lg">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Autonomy State</p>
            <p className="mt-1 text-lg font-bold text-cyan-400 group-hover:text-cyan-300 transition-colors">{stageLabelMap[pipelineStage]}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-white/5 px-5 py-4 transition hover:bg-white/10 hover:shadow-lg">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Avg Candidate Score</p>
            <p className="mt-1 text-2xl font-bold text-white tracking-tight">{analytics?.average_overall_score ?? 0}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-white/5 px-5 py-4 transition hover:bg-white/10 hover:shadow-lg">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Completed Interviews</p>
            <p className="mt-1 text-2xl font-bold text-white tracking-tight">{analytics?.completed_interviews ?? 0}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-white/5 px-5 py-4 transition hover:bg-white/10 hover:shadow-lg">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Last Hire Signal</p>
            <p className="mt-1 text-lg font-bold text-white">
              {analytics?.recent_hire_decisions?.[0]?.hire_signal || 'N/A'}
            </p>
          </div>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          <div className="relative rounded-2xl border border-white/10 bg-white/5 p-6 shadow-xl backdrop-blur-sm transition hover:bg-white/10">
            <div className="absolute -top-3 left-6 rounded-full bg-slate-800 px-3 py-1 text-[10px] font-bold uppercase tracking-widest text-emerald-400 shadow-sm border border-emerald-500/20">
              Before Interview
            </div>
            <h2 className="mt-3 text-xl font-semibold text-white">Company Setup</h2>
            <p className="mt-2 text-sm text-slate-400 leading-relaxed">
              Configure role requirements once. This calibrates all agents for every interview.
            </p>
            <div className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Role Title</label>
                <input
                  value={companySetup.role_title}
                  onChange={(event) => setCompanySetup((current) => ({ ...current, role_title: event.target.value }))}
                  className="glass-input"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Required Skills</label>
                <input
                  value={companySetup.must_have_skills}
                  onChange={(event) => setCompanySetup((current) => ({ ...current, must_have_skills: event.target.value }))}
                  className="glass-input"
                  placeholder="FastAPI, SQL, Redis"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Dealbreakers</label>
                <textarea
                  value={companySetup.dealbreakers}
                  onChange={(event) => setCompanySetup((current) => ({ ...current, dealbreakers: event.target.value }))}
                  rows={2}
                  className="glass-input"
                />
              </div>
              <button
                onClick={saveSetup}
                disabled={savingSetup}
                className="glass-btn w-full mt-2"
              >
                {savingSetup ? 'Saving setup...' : setupSaved ? 'Update Company Setup' : 'Save Company Setup'}
              </button>
              {setupError && <p className="text-xs text-rose-400 text-center">{setupError}</p>}
            </div>
          </div>

          <div className="relative rounded-2xl border border-cyan-500/30 bg-white/5 p-6 shadow-xl backdrop-blur-sm transition hover:shadow-cyan-500/10">
            <div className="absolute -top-3 left-6 rounded-full bg-slate-800 px-3 py-1 text-[10px] font-bold uppercase tracking-widest text-cyan-400 shadow-sm border border-cyan-500/30">
              During Interview
            </div>
            <h2 className="mt-3 text-xl font-semibold text-white">Autonomous Orchestrator</h2>
            <p className="mt-2 text-sm text-slate-400 leading-relaxed">
              Resume input is here. Upload candidate PDF (preferred) or paste text, then click Start Interview.
            </p>
            <div className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Candidate Name</label>
                <input
                  value={candidateName}
                  onChange={(event) => setCandidateName(event.target.value)}
                  className="glass-input"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Candidate Email</label>
                <input
                  value={candidateEmail}
                  onChange={(event) => setCandidateEmail(event.target.value)}
                  className="glass-input"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Target Role</label>
                <input
                  value={role}
                  onChange={(event) => setRole(event.target.value)}
                  className="glass-input"
                  placeholder="Role (e.g. Backend Engineer)"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Resume PDF</label>
                <input
                  type="file"
                  accept="application/pdf"
                  onChange={(event) => setResumeFile(event.target.files?.[0] || null)}
                  className="glass-input !py-1.5 block text-sm file:mr-4 file:rounded-full file:border-0 file:bg-cyan-500/20 file:px-4 file:py-1 file:text-sm file:font-semibold file:text-cyan-300 hover:file:bg-cyan-500/30 cursor-pointer"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">Candidate Resume</label>
                <textarea
                  value={resumeText}
                  onChange={(event) => setResumeText(event.target.value)}
                  rows={4}
                  className="glass-input font-mono text-xs"
                  placeholder="Fallback input: paste resume text when PDF is unavailable"
                />
              </div>
            </div>
            <button
              onClick={startInterviewFlow}
              disabled={loadingStart}
              className="glass-btn-primary w-full mt-6 flex justify-center py-3 text-base"
            >
              {loadingStart ? (
                <span className="flex items-center gap-2">
                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                  Launching Pipeline
                </span>
              ) : 'Start Interview'}
            </button>
            {startError && <p className="mt-3 text-center text-xs font-medium text-rose-400 bg-rose-500/10 py-2 rounded-lg">{startError}</p>}
          </div>

          <div className="relative rounded-2xl border border-white/10 bg-white/5 p-6 shadow-xl backdrop-blur-sm transition hover:bg-white/10">
            <div className="absolute -top-3 left-6 rounded-full bg-slate-800 px-3 py-1 text-[10px] font-bold uppercase tracking-widest text-[#a78bfa] shadow-sm border border-[#a78bfa]/30">
              After Interviews
            </div>
            <h2 className="mt-3 text-xl font-semibold text-white">Session Analyst & ROI</h2>
            <p className="mt-2 text-sm text-slate-400 leading-relaxed">
              Suggests which campuses to visit next semester based on hiring outcome ROI.
            </p>
            {finalReport && (
              <div className="mt-6 rounded-xl border border-purple-500/20 bg-purple-500/10 p-4">
                <p className="text-xs font-medium uppercase tracking-wider text-purple-300 mb-1">Last Report</p>
                <p className="text-lg font-bold text-white tracking-tight">{finalReport.hire_signal || 'Generated'} <span className="text-purple-300/60 font-normal">|</span> <span className="font-medium text-purple-200 text-base">Score: {finalReport.overall_score ?? 'N/A'}</span></p>
              </div>
            )}
            {analysisPreview && (
              <div className="mt-4 rounded-xl border border-white/5 bg-black/20 p-4">
                <p className="text-xs font-medium uppercase tracking-wider text-slate-400 mb-2">Resume Agent Intelligence</p>
                <div className="flex flex-wrap gap-2">
                  {(analysisPreview.attack_vectors || []).slice(0, 2).map((av, index) => (
                    <span key={index} className="px-2 py-1 rounded bg-rose-500/10 border border-rose-500/20 text-rose-300 text-[11px] leading-relaxed">
                      ⚠️ {av}
                    </span>
                  ))}
                </div>
              </div>
            )}
            <div className="mt-6">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">Suggested Campus Targets</p>
              <div className="space-y-3">
                {roiTargets.length === 0 && (
                  <div className="rounded-xl border border-white/5 bg-black/20 p-4 text-center text-sm text-slate-400 animate-pulse">
                    Loading ROI targets...
                  </div>
                )}
                {roiTargets.slice(0, 2).map((target) => (
                  <div key={target.college} className="group rounded-xl border border-white/5 bg-black/20 p-4 transition hover:bg-white/5 hover:border-purple-500/30">
                    <div className="flex justify-between items-center">
                      <p className="text-base font-semibold text-white">
                        {target.college}
                      </p>
                      <span className="rounded bg-purple-500/20 px-2 py-0.5 text-xs font-bold text-purple-300">
                        ROI {target.roi_score}
                      </span>
                    </div>
                    <p className="mt-2 text-xs text-slate-400 group-hover:text-slate-300 transition-colors leading-relaxed">{target.reason}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="mt-8 rounded-2xl border border-white/10 bg-black/20 p-6">
          <p className="text-sm font-semibold uppercase tracking-wider text-slate-400">Autonomous Pipeline Workflows</p>
          <div className="mt-4 flex flex-wrap gap-3">
            {[
              'Analyzing resume',
              'Generating strategy',
              'Evaluating depth',
              'Orchestrating next move',
              'Generating hire signal',
            ].map((step, idx) => (
              <div key={step} className="flex items-center gap-2">
                <div className="rounded-xl border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-4 py-2 text-xs font-semibold uppercase tracking-wide text-[#2dd4bf]">
                  {idx + 1}. {step}
                </div>
                {idx < 4 && <div className="text-slate-600 hidden sm:block">➔</div>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default DashboardPage