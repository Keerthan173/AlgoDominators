import { useNavigate } from 'react-router-dom'

import { useInterviewStore } from '../store/interviewStore'

function ReportPage() {
  const navigate = useNavigate()
  const finalReport = useInterviewStore((state) => state.finalReport)
  const resetInterview = useInterviewStore((state) => state.resetInterview)

  if (!finalReport) {
    return (
      <div className="mx-auto flex min-h-screen w-full items-center justify-center px-4 py-10 relative z-10 overflow-hidden animate-fade-in">
        <div className="panel p-10 max-w-xl text-center">
          <div className="bg-slate-800/50 p-6 rounded-full border border-white/10 mb-6 shadow-inner inline-flex">
            <svg className="w-12 h-12 text-slate-400 opacity-80" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
          </div>
          <h1 className="text-3xl font-bold text-white tracking-tight">No Report Found</h1>
          <p className="mt-3 text-base text-slate-400 font-medium">Complete an autonomous interview session to generate the final data-driven hire report.</p>
          <button
            onClick={() => navigate('/dashboard')}
            className="glass-btn-primary mt-8 px-8 py-3 w-full"
          >
            ← Back to Control Room
          </button>
        </div>
      </div>
    )
  }

  const asList = (value) => (Array.isArray(value) ? value : [])

  return (
    <div className="mx-auto flex min-h-screen w-full flex-col items-center px-4 py-10 relative z-10 overflow-hidden animate-slide-up">
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-[#a78bfa]/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="panel w-full max-w-6xl p-8 sm:p-10 mb-8 border-[#a78bfa]/20 shadow-[0_0_40px_rgba(167,139,250,0.05)] relative overflow-hidden">

        <div className="flex flex-wrap items-center justify-between gap-6 border-b border-white/5 pb-8 mb-8">
          <div>
            <div className="inline-flex items-center gap-2 mb-2">
              <span className="w-2 h-2 rounded-full bg-[#a78bfa] animate-glow-pulse"></span>
              <p className="text-[10px] font-bold uppercase tracking-widest text-[#a78bfa]">Phase 3: Post-Interview</p>
            </div>
            <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent tracking-tight">Session Analyst Report</h1>
          </div>
          <div className="rounded-2xl border border-purple-500/30 bg-purple-500/10 px-6 py-4 shadow-inner">
            <p className="text-[10px] font-bold uppercase tracking-widest text-purple-300/80 mb-1">Final Hire Signal</p>
            <p className="text-2xl font-black tracking-tight text-white capitalize drop-shadow-md">{finalReport.hire_signal || 'lean_no'}</p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="group rounded-2xl border border-white/5 bg-black/20 px-6 py-5 transition-all hover:bg-white/5">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Total Score</p>
            <p className="mt-2 text-3xl font-bold tracking-tighter text-white group-hover:text-cyan-400 transition-colors">{finalReport.overall_score ?? 0}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-black/20 px-6 py-5 transition-all hover:bg-white/5">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Skills Mapped</p>
            <p className="mt-2 text-3xl font-bold tracking-tighter text-white group-hover:text-emerald-400 transition-colors">{asList(finalReport.skill_map).length}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-black/20 px-6 py-5 transition-all hover:bg-white/5">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Detected Flags</p>
            <p className="mt-2 text-3xl font-bold tracking-tighter text-white group-hover:text-rose-400 transition-colors">{asList(finalReport.red_flags).length}</p>
          </div>
          <div className="group rounded-2xl border border-white/5 bg-black/20 px-6 py-5 transition-all hover:bg-white/5">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Key Strengths</p>
            <p className="mt-2 text-3xl font-bold tracking-tighter text-white group-hover:text-blue-400 transition-colors">{asList(finalReport.standout_moments).length}</p>
          </div>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          {/* Reasoning */}
          <div className="rounded-2xl border border-white/5 bg-black/20 p-6 flex flex-col transition hover:bg-white/5 hover:border-[#a78bfa]/20">
            <h2 className="text-[10px] font-bold uppercase tracking-widest text-[#a78bfa] mb-4 flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-[#a78bfa]"></span>
              Model Reasoning
            </h2>
            <ul className="space-y-3 flex-1">
              {asList(finalReport.reasoning).map((item) => (
                <li key={item} className="text-sm font-medium text-slate-300 leading-relaxed pl-3 border-l-[3px] border-[#a78bfa]/30">{item}</li>
              ))}
            </ul>
          </div>

          {/* Skill Map Evidence */}
          <div className="rounded-2xl border border-white/5 bg-black/20 p-6 flex flex-col transition hover:bg-white/5 hover:border-cyan-500/20">
            <h2 className="text-[10px] font-bold uppercase tracking-widest text-cyan-400 mb-4 flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400"></span>
              Skill Verification
            </h2>
            <ul className="space-y-3 flex-1">
              {asList(finalReport.skill_map).map((item) => (
                <li key={item} className="text-sm font-medium text-slate-300 leading-relaxed pl-3 border-l-[3px] border-cyan-500/30">{item}</li>
              ))}
            </ul>
          </div>

          {/* Voice Profile */}
          <div className="rounded-2xl border border-white/5 bg-black/20 p-6 flex flex-col transition hover:bg-white/5 hover:border-blue-500/20">
            <h2 className="text-[10px] font-bold uppercase tracking-widest text-blue-400 mb-4 flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-400"></span>
              Voice & Confidence Analysis
            </h2>
            <ul className="space-y-3 flex-1">
              {asList(finalReport.voice_confidence_profile).map((item) => (
                <li key={item} className="text-sm font-medium text-slate-300 leading-relaxed pl-3 border-l-[3px] border-blue-500/30">{item}</li>
              ))}
            </ul>
          </div>

          {/* Red Flags & Concerns */}
          <div className="grid gap-6">
            <div className="rounded-2xl border border-white/5 bg-black/20 p-6 flex flex-col transition hover:bg-white/5 hover:border-rose-500/20">
              <h2 className="text-[10px] font-bold uppercase tracking-widest text-rose-400 mb-4 flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-rose-400"></span>
                Detected Risks
              </h2>
              <ul className="space-y-3 flex-1">
                {asList(finalReport.red_flags).length > 0 ? asList(finalReport.red_flags).map((item) => (
                  <li key={item} className="text-sm font-medium text-rose-100/80 leading-relaxed pl-3 border-l-[3px] border-rose-500/40">{item}</li>
                )) : <li className="text-sm font-medium text-slate-500 italic">No significant red flags detected.</li>}
              </ul>
            </div>

            <div className="rounded-2xl border border-white/5 bg-black/20 p-6 flex flex-col transition hover:bg-white/5 hover:border-emerald-500/20">
              <h2 className="text-[10px] font-bold uppercase tracking-widest text-emerald-400 mb-4 flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                Onboarding Focus
              </h2>
              <ul className="space-y-3 flex-1">
                {asList(finalReport.onboarding_focus).map((item) => (
                  <li key={item} className="text-sm font-medium text-emerald-100/80 leading-relaxed pl-3 border-l-[3px] border-emerald-500/30">{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        <div className="mt-10 pt-8 border-t border-white/5 flex gap-4">
          <button
            onClick={() => {
              resetInterview()
              navigate('/dashboard')
            }}
            className="glass-btn-primary px-8 py-3 text-sm"
          >
            ← End Session & Return to Pipeline
          </button>
        </div>
      </div>
    </div>
  )
}

export default ReportPage
