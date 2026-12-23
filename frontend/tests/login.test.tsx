import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mockAuth = vi.hoisted(() => ({
  mode: 'firebase',
  signIn: vi.fn(),
  signInWithEmail: vi.fn(),
  createAccount: vi.fn(),
  sendPasswordReset: vi.fn(),
}))

vi.mock('../src/lib/auth.tsx', () => ({ useAuth: () => mockAuth }))

import Login from '../src/pages/Login.tsx'

describe('Firebase login page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockAuth.mode = 'firebase'
    mockAuth.signIn.mockResolvedValue(undefined)
    mockAuth.signInWithEmail.mockResolvedValue(undefined)
    mockAuth.createAccount.mockResolvedValue(undefined)
    mockAuth.sendPasswordReset.mockResolvedValue(undefined)
  })

  afterEach(() => {
    cleanup()
    vi.useRealTimers()
  })

  it('keeps Google sign-in and offers email sign-in and account creation', () => {
    render(<Login />)

    expect(screen.getByRole('button', { name: 'Continue with Google' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('type', 'email')
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: 'Sign in with email' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Create account' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Forgot password?' })).toBeInTheDocument()
  })

  it('validates email and new-account password before calling Firebase', async () => {
    const user = userEvent.setup()
    render(<Login />)

    await user.type(screen.getByLabelText('Email'), 'not-an-email')
    await user.type(screen.getByLabelText('Password'), 'short')
    await user.click(screen.getByRole('button', { name: 'Sign in with email' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter a valid email address.')
    expect(mockAuth.signInWithEmail).not.toHaveBeenCalled()

    await user.clear(screen.getByLabelText('Email'))
    await user.type(screen.getByLabelText('Email'), 'person@example.com')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    await user.click(screen.getByRole('button', { name: /^Create account$/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('at least 6 characters')
    expect(mockAuth.createAccount).not.toHaveBeenCalled()
  })

  it('creates an account and uses friendly errors without exposing raw SDK messages', async () => {
    const user = userEvent.setup()
    mockAuth.createAccount.mockRejectedValue({
      code: 'auth/email-already-in-use',
      message: 'raw provider detail',
    })
    render(<Login />)

    await user.type(screen.getByLabelText('Email'), 'person@example.com')
    await user.type(screen.getByLabelText('Password'), 'sample-pass-123')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    await user.click(screen.getByRole('button', { name: /^Create account$/ }))

    await waitFor(() => expect(mockAuth.createAccount).toHaveBeenCalledWith('person@example.com', 'sample-pass-123'))
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists')
    expect(screen.queryByText('raw provider detail')).not.toBeInTheDocument()
  })

  it('sends a password reset for a valid email', async () => {
    const user = userEvent.setup()
    render(<Login />)

    await user.type(screen.getByLabelText('Email'), 'person@example.com')
    await user.click(screen.getByRole('button', { name: 'Forgot password?' }))

    await waitFor(() => expect(mockAuth.sendPasswordReset).toHaveBeenCalledWith('person@example.com'))
    expect(await screen.findByText(/password-reset link/i)).toBeInTheDocument()
  })

  it('prevents duplicate submissions while an authentication request is pending', async () => {
    const user = userEvent.setup()
    let finishRequest!: () => void
    mockAuth.signInWithEmail.mockReturnValue(new Promise<void>((resolve) => { finishRequest = resolve }))
    render(<Login />)

    await user.type(screen.getByLabelText('Email'), 'person@example.com')
    await user.type(screen.getByLabelText('Password'), 'sample-pass-123')
    const submit = screen.getByRole('button', { name: 'Sign in with email' })
    fireEvent.click(submit)
    await waitFor(() => expect(mockAuth.signInWithEmail).toHaveBeenCalledOnce())
    expect(submit).toBeDisabled()
    fireEvent.click(submit)
    expect(mockAuth.signInWithEmail).toHaveBeenCalledOnce()

    finishRequest()
    await waitFor(() => expect(submit).toBeEnabled())
  })

  it('keeps Google sign-in routed through the existing auth action', async () => {
    const user = userEvent.setup()
    render(<Login />)

    await user.click(screen.getByRole('button', { name: 'Continue with Google' }))

    await waitFor(() => expect(mockAuth.signIn).toHaveBeenCalledOnce())
  })
})
