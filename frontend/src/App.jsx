import { Navigate, Route, Routes } from 'react-router-dom'

import DashboardPage from './pages/DashboardPage'
import InterviewPage from './pages/InterviewPage'
import LoginPage from './pages/LoginPage'
import ReportPage from './pages/ReportPage'
import { useInterviewStore } from './store/interviewStore'

function App() {
  const user = useInterviewStore((state) => state.user)

  return (
    <div className="min-h-screen">
      <Routes>
        <Route path="/" element={<LoginPage />} />
        <Route
          path="/dashboard"
          element={user ? <DashboardPage /> : <Navigate to="/" replace />}
        />
        <Route
          path="/interview"
          element={user ? <InterviewPage /> : <Navigate to="/" replace />}
        />
        <Route
          path="/report"
          element={user ? <ReportPage /> : <Navigate to="/" replace />}
        />
      </Routes>
    </div>
  )
}

export default App
