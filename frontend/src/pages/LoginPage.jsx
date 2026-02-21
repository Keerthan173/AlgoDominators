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
    <div className="mx-auto flex min-h-screen w-full max-w-5xl items-center px-4 py-8">
      <div className="grid w-full gap-6 md:grid-cols-2">
        <div className="panel p-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300">InterviewAI</p>
          <h1 className="mt-3 text-3xl font-bold text-white">Autonomous Multi-Agent Hiring System</h1>
          <p className="mt-3 text-sm text-slate-300">
            Resume intelligence before interviews, live AI guidance during interviews, and hiring analytics after.
          </p>
          <div className="mt-6 grid grid-cols-3 gap-3 text-center">
            <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2">
              <p className="text-xs text-slate-400">Resume</p>
              <p className="text-sm font-semibold text-white">Agent Screen</p>
            </div>
            <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2">
              <p className="text-xs text-slate-400">Interview</p>
              <p className="text-sm font-semibold text-white">AI Control</p>
            </div>
            <div className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2">
              <p className="text-xs text-slate-400">Post</p>
              <p className="text-sm font-semibold text-white">Hire Signal</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleLogin} className="panel w-full p-8">
          <h2 className="text-2xl font-semibold text-white">Welcome back</h2>
          <p className="mt-1 text-sm text-slate-300">Sign in to launch autonomous interview workflow</p>

          <div className="mt-6 space-y-4">
            <div>
              <label className="mb-1 block text-sm text-slate-300">Name</label>
              <input
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-white outline-none transition focus:border-cyan-500"
                placeholder="Hari"
                required
              />
            </div>

            <div>
              <label className="mb-1 block text-sm text-slate-300">Email</label>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-white outline-none transition focus:border-cyan-500"
                placeholder="hari@example.com"
                required
              />
            </div>
          </div>

          <button
            type="submit"
            className="mt-6 w-full rounded-lg bg-cyan-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-cyan-500"
          >
            Enter AI Control Room
          </button>
        </form>
      </div>
    </div>
  )
}

export default LoginPage