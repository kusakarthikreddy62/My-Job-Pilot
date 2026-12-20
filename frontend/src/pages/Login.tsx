import { Briefcase } from 'lucide-react'
import { useState } from 'react'
import { Button, ErrorNote, Notice } from '../components/ui.tsx'
import { useAuth } from '../lib/auth.tsx'

export default function Login() {
  const { signIn, mode } = useAuth()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  async function go() {
    setBusy(true)
    setErr(null)
    try {
      await signIn()
    } catch {
      setErr('Sign-in did not complete. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-full place-items-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-line bg-surface p-8 shadow-sm">
        <div className="mb-5 grid h-10 w-10 place-items-center rounded-xl bg-accent text-on-accent"><Briefcase className="h-5 w-5" aria-hidden /></div>
        <h1 className="text-2xl font-semibold tracking-tight">My Job Pilot</h1>
        <p className="mt-1 text-sm font-medium text-accent">Your Career Journey, Guided by AI.</p>
        <p className="mt-2 text-sm text-muted">Find jobs, improve your resume, prepare for interviews and keep track of every application in one place.</p>
        <div className="mt-6 space-y-3">
          {err && <ErrorNote message={err} />}
          <Button variant="primary" className="w-full" onClick={() => void go()} busy={busy}>
            {mode === 'dev' ? 'Continue as local test user' : 'Continue with Google'}
          </Button>
          {mode === 'dev' && <Notice>Local development mode: no real sign-in. Set VITE_AUTH_MODE=firebase to use Google sign-in.</Notice>}
        </div>
        <p className="mt-6 text-xs text-muted">My Job Pilot never applies to jobs for you. You always finish applications on the employer’s own site.</p>
      </div>
    </div>
  )
}
