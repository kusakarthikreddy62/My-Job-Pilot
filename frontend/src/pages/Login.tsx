import { Briefcase } from 'lucide-react'
import { useRef, useState } from 'react'
import { Button, ErrorNote, Notice, TextInput } from '../components/ui.tsx'
import { useAuth } from '../lib/auth.tsx'

type AuthOperation = 'google' | 'sign-in' | 'create-account' | 'password-reset'

function authErrorCode(error: unknown): string | undefined {
  if (typeof error !== 'object' || error === null || !('code' in error)) return undefined
  return typeof error.code === 'string' ? error.code : undefined
}

function friendlyAuthError(error: unknown, operation: AuthOperation): string {
  switch (authErrorCode(error)) {
    case 'auth/invalid-email':
      return 'Enter a valid email address and try again.'
    case 'auth/invalid-credential':
    case 'auth/user-not-found':
    case 'auth/wrong-password':
      return operation === 'password-reset'
        ? 'We could not send a reset email. Check the address and try again.'
        : 'Email or password is incorrect. Check your details and try again.'
    case 'auth/email-already-in-use':
      return 'An account with this email already exists. Try signing in instead.'
    case 'auth/weak-password':
      return 'Choose a password with at least 6 characters.'
    case 'auth/operation-not-allowed':
      return 'Email/password sign-in is not enabled for this Firebase project.'
    case 'auth/too-many-requests':
      return 'Too many attempts. Please wait a while and try again.'
    case 'auth/network-request-failed':
      return 'Could not connect. Check your internet connection and try again.'
    case 'auth/popup-closed-by-user':
      return 'Google sign-in was closed before it finished.'
    default:
      if (operation === 'password-reset') return 'Could not send a password-reset email. Please try again.'
      if (operation === 'create-account') return 'Could not create your account. Please try again.'
      return 'Sign-in did not complete. Please try again.'
  }
}

export default function Login() {
  const { signIn, signInWithEmail, createAccount, sendPasswordReset, mode } = useAuth()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [creatingAccount, setCreatingAccount] = useState(false)
  const busyRef = useRef(false)

  async function runAuth(operation: AuthOperation, action: () => Promise<void>, success?: string) {
    if (busyRef.current) return
    busyRef.current = true
    setBusy(true)
    setErr(null)
    setNotice(null)
    try {
      await action()
      if (success) setNotice(success)
    } catch (error) {
      setErr(friendlyAuthError(error, operation))
    } finally {
      busyRef.current = false
      setBusy(false)
    }
  }

  function validEmail(): string | null {
    const normalizedEmail = email.trim()
    if (!normalizedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
      setErr('Enter a valid email address.')
      setNotice(null)
      return null
    }
    return normalizedEmail
  }

  function submitEmail(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalizedEmail = validEmail()
    if (!normalizedEmail) return
    if (!password) {
      setErr('Enter your password.')
      setNotice(null)
      return
    }
    if (creatingAccount && password.length < 6) {
      setErr('Choose a password with at least 6 characters.')
      setNotice(null)
      return
    }
    const submit = creatingAccount ? createAccount : signInWithEmail
    void runAuth(creatingAccount ? 'create-account' : 'sign-in', () => submit(normalizedEmail, password))
  }

  function resetPassword() {
    const normalizedEmail = validEmail()
    if (!normalizedEmail) return
    void runAuth(
      'password-reset',
      () => sendPasswordReset(normalizedEmail),
      'If an account exists for this email, Firebase will send a password-reset link.',
    )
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
          {notice && <Notice tone="accent">{notice}</Notice>}
          {mode === 'firebase' && (
            <form className="space-y-3" onSubmit={submitEmail} noValidate>
              <TextInput
                id="auth-email"
                label="Email"
                type="email"
                autoComplete="email"
                maxLength={254}
                required
                disabled={busy}
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value)
                  setErr(null)
                  setNotice(null)
                }}
              />
              <TextInput
                id="auth-password"
                label="Password"
                type="password"
                autoComplete={creatingAccount ? 'new-password' : 'current-password'}
                required
                disabled={busy}
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value)
                  setErr(null)
                  setNotice(null)
                }}
              />
              <Button type="submit" variant="primary" className="w-full" busy={busy}>
                {creatingAccount ? 'Create account' : 'Sign in with email'}
              </Button>
              <div className="flex flex-wrap justify-between gap-2 text-sm">
                {!creatingAccount && (
                  <button type="button" className="text-accent underline" disabled={busy} onClick={resetPassword}>
                    Forgot password?
                  </button>
                )}
                <button
                  type="button"
                  className="text-accent underline"
                  disabled={busy}
                  onClick={() => {
                    setCreatingAccount((current) => !current)
                    setErr(null)
                    setNotice(null)
                  }}
                >
                  {creatingAccount ? 'Already have an account? Sign in' : 'Create account'}
                </button>
              </div>
            </form>
          )}
          <Button variant="primary" className="w-full" onClick={() => void runAuth('google', signIn)} busy={busy}>
            {mode === 'dev' ? 'Continue as local test user' : 'Continue with Google'}
          </Button>
          {mode === 'dev' && <Notice>Local development mode: no real sign-in. Set VITE_AUTH_MODE=firebase to use Google or email sign-in.</Notice>}
        </div>
        <p className="mt-6 text-xs text-muted">My Job Pilot never applies to jobs for you. You always finish applications on the employer’s own site.</p>
      </div>
    </div>
  )
}
