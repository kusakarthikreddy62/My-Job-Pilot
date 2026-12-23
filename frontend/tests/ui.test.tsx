import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { Button, EmptyState, ErrorNote, TextInput } from '../src/components/ui.tsx'
import Login from '../src/pages/Login.tsx'
import { AuthProvider } from '../src/lib/auth.tsx'
import { ThemeProvider, useTheme } from '../src/lib/theme.tsx'

describe('ui components', () => {
  it('Button is disabled while busy', () => {
    render(<Button busy>Save</Button>)
    expect(screen.getByRole('button', { name: /save/i })).toBeDisabled()
  })
  it('EmptyState shows title and text', () => {
    render(<EmptyState title="Nothing here" text="Add something." />)
    expect(screen.getByText('Nothing here')).toBeInTheDocument()
  })
  it('ErrorNote is announced and retry works', async () => {
    const retry = vi.fn()
    render(<ErrorNote message="Broke" onRetry={retry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Broke')
    await userEvent.click(screen.getByRole('button', { name: /try again/i }))
    expect(retry).toHaveBeenCalledOnce()
  })
  it('TextInput links its label to the input', () => {
    render(<TextInput label="Company" />)
    expect(screen.getByLabelText('Company')).toBeInTheDocument()
  })
})

describe('theme', () => {
  function Probe() {
    const { theme, toggle } = useTheme()
    return <button onClick={toggle}>theme:{theme}</button>
  }
  it('toggles, applies the dark class and remembers the choice', async () => {
    localStorage.setItem('jobpilot-theme', 'light')
    render(<ThemeProvider><Probe /></ThemeProvider>)
    await userEvent.click(screen.getByRole('button', { name: /theme:light/i }))
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(localStorage.getItem('jobpilot-theme')).toBe('dark')
  })
})

describe('Login page', () => {
  it('shows the brand, tagline and the never-auto-apply promise', () => {
    render(<MemoryRouter><ThemeProvider><AuthProvider><Login /></AuthProvider></ThemeProvider></MemoryRouter>)
    expect(screen.getByText('Your Career Journey, Guided by AI.')).toBeInTheDocument()
    expect(screen.getByText(/never applies to jobs for you/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue as local test user' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Email')).not.toBeInTheDocument()
  })
})
