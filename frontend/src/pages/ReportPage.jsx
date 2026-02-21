import { useNavigate } from 'react-router-dom'

import { useInterviewStore } from '../store/interviewStore'

function ReportPage() {
  const navigate = useNavigate()
  const finalReport = useInterviewStore((state) => state.finalReport)
  const resetInterview = useInterviewStore((state) => state.resetInterview)

  if (!finalReport) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-10">
        <div className="panel p-6">
          <h1 className="text-2xl font-semibold text-white">No report found</h1>
          <p className="mt-2 text-sm text-slate-300">Complete an interview to generate the final hire report.</p>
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

  const asList = (value) => (Array.isArray(value) ? value : [])

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10">
      <div className="panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-400">After Interview</p>
            <h1 className="text-2xl font-semibold text-white">Session Analyst Report</h1>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Hire signal</p>
            <p className="text-sm font-semibold text-cyan-300">{finalReport.hire_signal || 'lean_no'}</p>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Overall score</p>
            <p className="text-sm font-semibold text-white">{finalReport.overall_score ?? 0}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Skill map points</p>
            <p className="text-sm font-semibold text-white">{asList(finalReport.skill_map).length}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Red flags</p>
            <p className="text-sm font-semibold text-white">{asList(finalReport.red_flags).length}</p>
          </div>
          <div className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2">
            <p className="text-xs text-slate-400">Standout moments</p>
            <p className="text-sm font-semibold text-white">{asList(finalReport.standout_moments).length}</p>
          </div>
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Reasoning</h2>
            <ul className="mt-2 space-y-1 text-sm text-slate-200">
              {asList(finalReport.reasoning).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Skill Map Evidence</h2>
            <ul className="mt-2 space-y-1 text-sm text-slate-200">
              {asList(finalReport.skill_map).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Voice Confidence Profile</h2>
            <ul className="mt-2 space-y-1 text-sm text-slate-200">
              {asList(finalReport.voice_confidence_profile).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Red Flags</h2>
            <ul className="mt-2 space-y-1 text-sm text-amber-200">
              {asList(finalReport.red_flags).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Onboarding Focus</h2>
            <ul className="mt-2 space-y-1 text-sm text-slate-200">
              {asList(finalReport.onboarding_focus).map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap gap-2">
          <button
            onClick={() => {
              resetInterview()
              navigate('/dashboard')
            }}
            className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    </div>
  )
}

export default ReportPage
