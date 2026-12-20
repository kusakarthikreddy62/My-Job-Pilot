export type Status = 'saved' | 'interested' | 'applied' | 'assessment' | 'interview' | 'offer' | 'rejected' | 'withdrawn'
export const STATUSES: Status[] = ['saved', 'interested', 'applied', 'assessment', 'interview', 'offer', 'rejected', 'withdrawn']

export interface Job {
  id?: string
  source: string
  title: string
  company: string
  url: string
  location: string | null
  work_mode: string | null
  job_type: string | null
  experience?: string | null
  salary_text: string | null
  description: string | null
  skills: string[]
  posted_at: string | null
  last_checked?: string | null
  dedupe_key: string
  possibly_expired?: boolean
  also_listed_on?: string[]
}
export interface SavedJob {
  id: number
  source: string
  title: string
  company: string
  url: string
  location: string | null
  work_mode: string | null
  job_type: string | null
  salary_text: string | null
  description: string | null
  skills: string[]
  posted_at: string | null
  dedupe_key: string
  saved_at: string
}
export interface SourceStatus {
  source: string
  ok: boolean
  count: number
  error: string | null
  attribution: string | null
}
export interface JobSearchResult {
  jobs: Job[]
  total: number
  page: number
  pages: number
  page_size: number
  sources: SourceStatus[]
}
export interface LinkStatus {
  status: 'ok' | 'expired' | 'unknown'
  detail: string
}
export interface Preferences {
  keywords: string
  location: string
  experience: '' | 'fresher' | 'experienced'
  job_type: '' | 'full_time' | 'internship' | 'part_time' | 'contract'
  work_mode: '' | 'remote' | 'hybrid'
}
export interface Application {
  id: number
  company: string
  job_title: string
  job_url: string | null
  status: Status
  applied_on: string | null
  interview_date: string | null
  reminder_date: string | null
  notes: string | null
  saved_job_id: number | null
  created_at: string
  updated_at: string
}
export interface ApplicationDetail extends Application {
  history: { from_status: string | null; to_status: string; at: string }[]
}
export interface Suggestion {
  existing: string
  suggested: string
  why: string
  requirement: string
  needs_review: boolean
  warning: string | null
}
export interface ResumeAnalysis {
  score: number
  score_basis: string
  disclaimer: string
  resume_skills: string[]
  job_skills: string[]
  matching_skills: string[]
  missing_skills: string[]
  skills_needing_evidence: string[]
  missing_keywords: string[]
  sections_found: Record<string, boolean>
  formatting_issues: string[]
  suggestions: Suggestion[]
  extracted: Record<string, string[]>
  missing_information: string[]
  ai_used: boolean
  ai_note: string | null
  resume_text: string
  stored: string
}
export interface InterviewQuestion {
  id: string
  topic: string
  question: string
  answer: string
  simple_explanation: string
  example: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  follow_ups: string[]
  related_topics: string[]
  provenance: 'curated_practice' | 'ai_generated' | 'community_reported'
}
export interface CompanyPrep {
  company: string
  role: string
  verified_questions: InterviewQuestion[]
  verified_note: string
  community_reported: InterviewQuestion[]
  community_note: string
  commonly_reported_topics: string[]
  commonly_reported_note: string
  questions: InterviewQuestion[]
  ai_error: string | null
  label: string
}
export interface CodingMeta {
  topics: string[]
  companies: Record<string, string[]>
  company_note: string
}
export interface CodingProblem {
  id: string
  topic: string
  title: string
  difficulty: 'Easy' | 'Medium' | 'Hard'
  statement: string
  examples: { input: string; output: string; note: string }[]
  constraints: string[]
  hints: string[]
  similar: string[]
  test_cases?: { input: string; expected: string }[]
  solved?: boolean
  python?: string
  java?: string
  explanation?: string
  time?: string
  space?: string
}
export interface AptitudeQuestion {
  id: string
  category: string
  topic: string
  difficulty: string
  question: string
  options: string[]
}
export interface AptitudeResult {
  total: number
  correct: number
  session_id: string
  results: {
    id: string
    category: string
    chosen: number
    correct_index: number
    is_correct: boolean
    explanation: string
    shortcut: string | null
    similar: string[]
    question: string
    options: string[]
  }[]
}
export interface AptitudeHistory {
  by_category: { category: string; attempted: number; correct: number }[]
  sessions: { session_id: string; at: string; total: number; correct: number }[]
  total_attempted: number
}
export interface Dashboard {
  applications: { by_status: Record<string, number>; total: number }
  saved_jobs: { total: number; recent: { id: number; title: string; company: string; url: string }[] }
  resume: { last_score: number; last_job: string | null; at: string } | null
  recent_activity: { at: string; text: string }[]
  next_actions: { text: string; to: string }[]
  resume_history: { job: string | null; score: number; at: string }[]
  upcoming: { id: number; company: string; job_title: string; status: string; reminder_date: string | null; interview_date: string | null }[]
  aptitude: { attempted: number; correct: number }
  coding: { solved: number }
  interview: { reviewed: number }
}
export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}
export interface CodingProgress {
  topic: string
  total: number
  solved: number
}
export interface AnswerFeedback {
  strengths: string[]
  improvements: string[]
  missing_points: string[]
  overall: string
  note: string
}
