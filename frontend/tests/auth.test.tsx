import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const firebaseApp = vi.hoisted(() => ({
  initializeApp: vi.fn(),
  getApps: vi.fn(),
}))

const firebaseAuth = vi.hoisted(() => ({
  instance: { currentUser: null },
  getAuth: vi.fn(),
  onAuthStateChanged: vi.fn(),
  GoogleAuthProvider: vi.fn(function GoogleAuthProvider() { return { providerId: 'google.com' } }),
  signInWithPopup: vi.fn(),
  signInWithEmailAndPassword: vi.fn(),
  createUserWithEmailAndPassword: vi.fn(),
  sendPasswordResetEmail: vi.fn(),
  signOut: vi.fn(),
}))

vi.mock('firebase/app', () => firebaseApp)
vi.mock('firebase/auth', () => firebaseAuth)

describe('Firebase auth actions', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_AUTH_MODE', 'firebase')
    vi.resetModules()
    vi.clearAllMocks()
    firebaseApp.initializeApp.mockReturnValue({})
    firebaseApp.getApps.mockReturnValue([])
    firebaseAuth.getAuth.mockReturnValue(firebaseAuth.instance)
    firebaseAuth.onAuthStateChanged.mockImplementation((_auth, callback) => {
      callback(null)
      return vi.fn()
    })
    firebaseAuth.signInWithPopup.mockResolvedValue({})
    firebaseAuth.signInWithEmailAndPassword.mockResolvedValue({})
    firebaseAuth.createUserWithEmailAndPassword.mockResolvedValue({})
    firebaseAuth.sendPasswordResetEmail.mockResolvedValue(undefined)
    firebaseAuth.signOut.mockResolvedValue(undefined)
  })

  afterEach(() => {
    vi.unstubAllEnvs()
  })

  it('calls Firebase email sign-in, account creation and password-reset APIs', async () => {
    const user = userEvent.setup()
    const { AuthProvider, useAuth } = await import('../src/lib/auth.tsx')

    function Probe() {
      const auth = useAuth()
      return (
        <>
          <button onClick={() => void auth.signInWithEmail('person@example.com', 'sample-pass-123')}>Email sign-in</button>
          <button onClick={() => void auth.createAccount('person@example.com', 'sample-pass-123')}>Create account</button>
          <button onClick={() => void auth.sendPasswordReset('person@example.com')}>Reset password</button>
          <button onClick={() => void auth.signIn()}>Google sign-in</button>
        </>
      )
    }

    render(<AuthProvider><Probe /></AuthProvider>)
    await waitFor(() => expect(firebaseAuth.onAuthStateChanged).toHaveBeenCalledOnce())

    await user.click(screen.getByRole('button', { name: 'Email sign-in' }))
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    await user.click(screen.getByRole('button', { name: 'Reset password' }))
    await user.click(screen.getByRole('button', { name: 'Google sign-in' }))

    await waitFor(() => {
      expect(firebaseAuth.signInWithEmailAndPassword).toHaveBeenCalledWith(
        firebaseAuth.instance,
        'person@example.com',
        'sample-pass-123',
      )
      expect(firebaseAuth.createUserWithEmailAndPassword).toHaveBeenCalledWith(
        firebaseAuth.instance,
        'person@example.com',
        'sample-pass-123',
      )
      expect(firebaseAuth.sendPasswordResetEmail).toHaveBeenCalledWith(firebaseAuth.instance, 'person@example.com')
      expect(firebaseAuth.signInWithPopup).toHaveBeenCalledWith(firebaseAuth.instance, expect.any(Object))
    })
  })
})
