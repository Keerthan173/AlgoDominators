import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useInterviewStore } from '../store/interviewStore'

function LoginPage() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const navigate = useNavigate()
  const setUser = useInterviewStore((state) => state.setUser)

  const handleLogin = (event) => {
    event.preventDefault()
    if (!name.trim() || !email.trim()) {
      return
    }

    setUser({ name: name.trim(), email: email.trim() })
    navigate('/dashboard')
  }

  return (
    <div className="mx-auto flex min-h-screen w-full items-center justify-center px-4 py-8 relative z-10 overflow-hidden">
      {/* Decorative background glow elements */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-cyan-500/20 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-blue-600/20 rounded-full blur-[120px] pointer-events-none" />

      <div className="grid w-full max-w-5xl gap-6 md:grid-cols-2 relative z-20 animate-slide-up">
        <div className="panel p-10 flex flex-col justify-center">
          <p className="text-xs font-bold uppercase tracking-widest text-cyan-400">InterviewAI</p>
          <h1 className="mt-4 text-4xl lg:text-5xl font-bold bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent leading-tight">Autonomous Multi-Agent Hiring System</h1>
          <p className="mt-4 text-base text-slate-400 leading-relaxed font-medium">
            Analyze resumes before interviews. Get real-time AI guidance and speech analysis during interviews. Generate deep-dive data-driven hiring signals.
          </p>
          <div className="mt-8 grid grid-cols-3 gap-4 text-center">
            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition-all hover:bg-white/5 hover:border-cyan-500/30">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-1">Phase 1</p>
              <p className="text-sm font-bold text-cyan-400">Resume Agent</p>
            </div>
            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition-all hover:bg-white/5 hover:border-blue-500/30">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-1">Phase 2</p>
              <p className="text-sm font-bold text-blue-400">Live AI Copilot</p>
            </div>
            <div className="rounded-2xl border border-white/5 bg-black/20 p-4 transition-all hover:bg-white/5 hover:border-purple-500/30">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-1">Phase 3</p>
              <p className="text-sm font-bold text-purple-400">Session Analyst</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleLogin} className="panel w-full p-10 flex flex-col justify-center bg-black/40 backdrop-blur-2xl border-white/10 relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-cyan-500/10 rounded-bl-full blur-[40px] pointer-events-none"></div>

          <h2 className="text-3xl font-bold text-white tracking-tight">System Access</h2>
          <p className="mt-2 text-sm text-slate-400 font-medium tracking-wide">Enter your credentials to launch autonomous workloads</p>

          <div className="mt-8 space-y-5">
            <div>
              <label className="mb-2 block text-xs font-bold uppercase tracking-widest text-slate-400">Authorized Name</label>
              <input
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                className="glass-input !py-3 !text-base shadow-lg bg-black/30"
                placeholder="E.g. Engineering Manager"
                required
              />
            </div>

            <div>
              <label className="mb-2 block text-xs font-bold uppercase tracking-widest text-slate-400">Corporate Email</label>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="glass-input !py-3 !text-base shadow-lg bg-black/30"
                placeholder="manager@company.com"
                required
              />
            </div>
          </div>

          <button
            type="submit"
            className="glass-btn-primary mt-8 w-full py-4 text-base font-bold tracking-wide uppercase shadow-[0_0_20px_rgba(6,182,212,0.4)] transition hover:-translate-y-0.5"
          >
            Authenticate & Launch Control Room
          </button>
        </form>
      </div>
    </div>
  )
}

export default LoginPage