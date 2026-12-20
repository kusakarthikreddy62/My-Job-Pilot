import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mockApi = vi.hoisted(() => ({
  searchJobs: vi.fn(),
  savedJobs: vi.fn(),
  getPrefs: vi.fn(),
  dashboard: vi.fn(),
  savePrefs: vi.fn(),
  saveJob: vi.fn(),
  unsaveJob: vi.fn(),
  markApplied: vi.fn(),
  checkLink: vi.fn(),
  applications: vi.fn(),
  application: vi.fn(),
  createApplication: vi.fn(),
  updateApplication: vi.fn(),
  deleteApplication: vi.fn(),
  aptitudeMeta: vi.fn(),
  aptitudeHistory: vi.fn(),
  aptitudeQuestions: vi.fn(),
  aptitudeSubmit: vi.fn(),
  codingMeta: vi.fn(),
  codingList: vi.fn(),
  codingSolution: vi.fn(),
  codingProgress: vi.fn(),
  codingMark: vi.fn(),
}))

vi.mock('../src/lib/api.ts', () => ({ api: mockApi, downloadFile: vi.fn(), setTokenProvider: vi.fn() }))
vi.mock('../src/lib/auth.tsx', () => ({
  useAuth: () => ({ user: { uid: 'test', name: 'Test User', email: 'test@example.com' }, loading: false, mode: 'dev', signIn: vi.fn(), signOut: vi.fn() }),
}))

import Jobs from '../src/pages/Jobs.tsx'
import Aptitude from '../src/pages/Aptitude.tsx'
import Dashboard from '../src/pages/Dashboard.tsx'
import Coding from '../src/pages/Coding.tsx'
import Tracker from '../src/pages/Tracker.tsx'

beforeEach(() => {
  vi.clearAllMocks()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('frontend integration fixes', () => {
  it('sends the stale-job filter and renders partial provider results', async () => {
    mockApi.savedJobs.mockResolvedValue([])
    mockApi.getPrefs.mockResolvedValue({ keywords: '', location: '', experience: '', job_type: '', work_mode: '' })
    mockApi.searchJobs.mockResolvedValue({
      jobs: [],
      total: 0,
      page: 1,
      pages: 1,
      page_size: 20,
      sources: [{ source: 'adzuna', ok: false, count: 2, error: 'Partial results; later page unavailable', attribution: 'Jobs via Adzuna' }],
    })

    render(<MemoryRouter><Jobs /></MemoryRouter>)
    await screen.findByText(/search for opportunities/i)

    fireEvent.click(screen.getByRole('checkbox', { name: /hide possibly expired jobs/i }))
    fireEvent.click(screen.getByRole('button', { name: /search jobs/i }))

    await waitFor(() => expect(mockApi.searchJobs).toHaveBeenCalled())
    expect(mockApi.searchJobs.mock.calls.at(-1)?.[0]).toMatchObject({ exclude_expired: 'true' })
    expect(await screen.findByText(/partial results/i)).toBeTruthy()
  })

  it('resets the aptitude timer per question and prevents duplicate submission', async () => {
    mockApi.aptitudeMeta.mockResolvedValue({
      categories: ['Quantitative Aptitude'],
      topics: ['Number Systems'],
      companies: {},
      company_note: '',
    })
    mockApi.aptitudeHistory.mockResolvedValue({ by_category: [], sessions: [], total_attempted: 0 })
    mockApi.aptitudeQuestions.mockResolvedValue({
      session_id: 's1',
      questions: [
        { id: 'q1', category: 'Quantitative Aptitude', topic: 'Number Systems', difficulty: 'Easy', question: 'First?', options: ['A', 'B', 'C', 'D'] },
        { id: 'q2', category: 'Quantitative Aptitude', topic: 'Number Systems', difficulty: 'Easy', question: 'Second?', options: ['A', 'B', 'C', 'D'] },
      ],
    })
    mockApi.aptitudeSubmit.mockResolvedValue({ total: 1, correct: 1, session_id: 's1', results: [] })

    render(<MemoryRouter><Aptitude /></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: /^start$/i }))

    expect(await screen.findByText(/1:30/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /next/i }))
    expect(await screen.findByText(/1:30/)).toBeTruthy()

    fireEvent.click(screen.getByRole('radio', { name: 'A' }))
    fireEvent.click(screen.getByRole('button', { name: /submit test/i }))
    fireEvent.click(screen.getByRole('button', { name: /submit test/i }))
    await Promise.resolve()
    expect(mockApi.aptitudeSubmit).toHaveBeenCalledTimes(1)
  })

  it('shows dashboard preference errors and retries independently', async () => {
    mockApi.dashboard.mockResolvedValue({
      applications: { by_status: {}, total: 0 },
      saved_jobs: { total: 0, recent: [] },
      resume: null,
      recent_activity: [],
      next_actions: [],
      resume_history: [],
      upcoming: [],
      aptitude: { attempted: 0, correct: 0 },
      coding: { solved: 0 },
      interview: { reviewed: 0 },
    })
    mockApi.getPrefs.mockRejectedValueOnce(new Error('Preferences unavailable')).mockResolvedValueOnce({
      keywords: '', location: '', experience: '', job_type: '', work_mode: '',
    })

    render(<MemoryRouter><Dashboard /></MemoryRouter>)
    expect(await screen.findByText(/preferences unavailable/i)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /try again/i }))
    await waitFor(() => expect(mockApi.getPrefs).toHaveBeenCalledTimes(2))
  })

  it('disables repeated coding solved actions and allows retry after failure', async () => {
    mockApi.codingMeta.mockResolvedValue({ topics: ['Arrays'], companies: {}, company_note: '' })
    mockApi.codingProgress.mockResolvedValue([])
    mockApi.codingList.mockResolvedValue([{
      id: 'p1', topic: 'Arrays', title: 'Two Sum', difficulty: 'Easy',
      statement: 'Find values', examples: [], constraints: [], hints: [], similar: [],
      test_cases: [{ input: '1', expected: '1' }],
    }])
    mockApi.codingMark.mockRejectedValueOnce(new Error('Save failed')).mockResolvedValueOnce({ ok: true })

    render(<MemoryRouter><Coding /></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: /two sum/i }))
    const mark = await screen.findByRole('button', { name: /i solved it/i })
    fireEvent.click(mark)
    expect(await screen.findByText(/save failed/i)).toBeTruthy()
    fireEvent.click(mark)
    await waitFor(() => expect(mockApi.codingMark).toHaveBeenCalledTimes(2))
    expect(mark).toBeDisabled()
  })

  it('shows application history errors with retry', async () => {
    mockApi.applications.mockResolvedValue([{
      id: 1, company: 'Acme', job_title: 'Developer', job_url: null, status: 'saved',
      applied_on: null, interview_date: null, reminder_date: null, notes: null,
      saved_job_id: null, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
    }])
    mockApi.application.mockRejectedValueOnce(new Error('History unavailable')).mockResolvedValueOnce({
      id: 1, company: 'Acme', job_title: 'Developer', job_url: null, status: 'saved',
      applied_on: null, interview_date: null, reminder_date: null, notes: null,
      saved_job_id: null, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
      history: [{ from_status: null, to_status: 'saved', at: '2026-01-01T00:00:00Z' }],
    })

    render(<MemoryRouter><Tracker /></MemoryRouter>)
    fireEvent.click(await screen.findByRole('button', { name: /history/i }))
    expect(await screen.findByText(/history unavailable/i)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /try again/i }))
    await waitFor(() => expect(mockApi.application).toHaveBeenCalledTimes(2))
  })
})
