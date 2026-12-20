import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout.tsx'
import { Spinner } from './components/ui.tsx'
import { useAuth } from './lib/auth.tsx'
import Aptitude from './pages/Aptitude.tsx'
import Assistant from './pages/Assistant.tsx'
import Coding from './pages/Coding.tsx'
import Dashboard from './pages/Dashboard.tsx'
import Interview from './pages/Interview.tsx'
import Jobs from './pages/Jobs.tsx'
import Login from './pages/Login.tsx'
import Settings from './pages/Settings.tsx'
import Resume from './pages/Resume.tsx'
import Tracker from './pages/Tracker.tsx'

export default function App() {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8"><Spinner text="Starting…" /></div>
  if (!user) return <Login />
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="resume" element={<Resume />} />
        <Route path="interview" element={<Interview />} />
        <Route path="coding" element={<Coding />} />
        <Route path="aptitude" element={<Aptitude />} />
        <Route path="tracker" element={<Tracker />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
