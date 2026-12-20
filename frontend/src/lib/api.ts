import type {
  Application, ApplicationDetail, AptitudeHistory, AptitudeQuestion, AptitudeResult, ChatTurn, CodingMeta, CodingProblem,
  AnswerFeedback, CodingProgress, CompanyPrep, Dashboard, InterviewQuestion, Job, JobSearchResult, LinkStatus, Preferences, ResumeAnalysis, SavedJob,
} from '../types.ts'

const BASE = ((import.meta.env.VITE_API_BASE as string | undefined) ?? '').replace(/\/$/, '')
let tokenProvider: () => Promise<string | null> = async () => null
export const setTokenProvider = (fn: () => Promise<string | null>) => {
  tokenProvider = fn
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/** Turn FastAPI's error body (string or validation list) into a short, human-readable message. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { loc?: unknown[]; msg?: string }
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : ''
    return field ? `Please check “${field}”: ${first.msg ?? 'invalid value'}` : (first.msg ?? 'Invalid input.')
  }
  if (status === 401) return 'Please sign in again.'
  if (status === 429) return 'Too many requests. Please wait a moment and try again.'
  if (status >= 500) return 'Something went wrong on our side. Please try again.'
  return 'Request failed.'
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = await tokenProvider()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  let res: Response
  try {
    res = await fetch(BASE + path, { ...init, headers })
  } catch {
    throw new ApiError('Cannot reach the server. Check your internet connection and that the backend is running.', 0)
  }
  if (res.status === 204) return undefined as T
  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    /* non-JSON body */
  }
  if (!res.ok) throw new ApiError(errorMessage(body, res.status), res.status)
  return body as T
}

const json = (method: string, data: unknown): RequestInit => ({ method, body: JSON.stringify(data) })
const qs = (o: Record<string, string | number | undefined | null>) => {
  const p = new URLSearchParams()
  Object.entries(o).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  })
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  upcoming: () => request<Application[]>('/api/applications/upcoming'),
  dashboard: () => request<Dashboard>('/api/me/dashboard'),
  getPrefs: () => request<Preferences>('/api/me/preferences'),
  savePrefs: (p: Preferences) => request<Preferences>('/api/me/preferences', json('PUT', p)),

  searchJobs: (f: Record<string, string | undefined>) => request<JobSearchResult>(`/api/jobs/search${qs(f)}`),
  checkLink: (url: string) => request<LinkStatus>('/api/jobs/check-link', json('POST', { url })),
  savedJobs: () => request<SavedJob[]>('/api/jobs/saved'),
  saveJob: (j: Job) => request<SavedJob>('/api/jobs/saved', json('POST', j)),
  unsaveJob: (id: number) => request<void>(`/api/jobs/saved/${id}`, { method: 'DELETE' }),
  markApplied: (j: Job) => request<{ application_id: number }>('/api/jobs/applied', json('POST', j)),

  applications: () => request<Application[]>('/api/applications'),
  application: (id: number) => request<ApplicationDetail>(`/api/applications/${id}`),
  createApplication: (a: Partial<Application>) => request<Application>('/api/applications', json('POST', a)),
  updateApplication: (id: number, a: Partial<Application>) => request<Application>(`/api/applications/${id}`, json('PATCH', a)),
  deleteApplication: (id: number) => request<void>(`/api/applications/${id}`, { method: 'DELETE' }),

  deleteResumeHistory: () => request<{ deleted: number }>('/api/resume/history', { method: 'DELETE' }),
  interviewFeedback: (question: string, answer: string) => request<AnswerFeedback>('/api/interview/feedback', json('POST', { question, answer })),
  analyzeResume: (form: FormData) => request<ResumeAnalysis>('/api/resume/analyze', { method: 'POST', body: form }),

  interviewGeneral: (topic?: string) => request<{ topics: string[]; questions: InterviewQuestion[]; label: string }>(`/api/interview/general${qs({ topic })}`),
  interviewJob: (job_title: string, description: string) =>
    request<{ questions: InterviewQuestion[]; label: string }>('/api/interview/job-specific', json('POST', { job_title, description })),
  interviewCompany: (company: string, role: string) => request<CompanyPrep>('/api/interview/company', json('POST', { company, role })),
  reviewed: (item_id: string, category?: string) => request<void>('/api/practice/reviewed', json('POST', { item_id, category })),

  codingMeta: () => request<CodingMeta>('/api/practice/coding/meta'),
  codingList: (f: Record<string, string | undefined>) => request<CodingProblem[]>(`/api/practice/coding${qs(f)}`),
  codingSolution: (id: string) => request<CodingProblem>(`/api/practice/coding/${id}/solution`),
  codingProgress: () => request<CodingProgress[]>('/api/practice/coding/progress'),
  deleteMyData: () => request<{ deleted: Record<string, number> }>('/api/me/data?confirm=DELETE', { method: 'DELETE' }),
  codingMark: (id: string, solved: boolean) => request<void>(`/api/practice/coding/${id}/solved?solved=${solved}`, { method: 'POST' }),

  aptitudeMeta: () => request<{ categories: string[]; topics: string[]; companies: Record<string, string[]>; company_note: string }>('/api/practice/aptitude/meta'),
  aptitudeQuestions: (f: Record<string, string | number | undefined>) =>
    request<{ session_id: string; questions: AptitudeQuestion[] }>(`/api/practice/aptitude/questions${qs(f)}`),
  aptitudeSubmit: (session_id: string, answers: Record<string, number>) =>
    request<AptitudeResult>('/api/practice/aptitude/submit', json('POST', { session_id, answers })),
  aptitudeHistory: () => request<AptitudeHistory>('/api/practice/aptitude/history'),

  chat: (message: string, history: ChatTurn[], context?: string) =>
    request<{ reply: string; note: string }>('/api/ai/chat', json('POST', { message, history, context })),
}

/** Download helper for endpoints that return a file (needs the sign-in token, so a plain link will not work). */
export async function downloadFile(path: string, filename: string, init: RequestInit = {}): Promise<void> {
  const headers = new Headers(init.headers)
  const token = await tokenProvider()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body) headers.set('Content-Type', 'application/json')
  let res: Response
  try {
    res = await fetch(BASE + path, { ...init, headers })
  } catch {
    throw new ApiError('Cannot reach the server. Check your internet connection and that the backend is running.', 0)
  }
  if (!res.ok) {
    let body: unknown = null
    try { body = await res.json() } catch { /* not JSON */ }
    throw new ApiError(errorMessage(body, res.status), res.status)
  }
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
