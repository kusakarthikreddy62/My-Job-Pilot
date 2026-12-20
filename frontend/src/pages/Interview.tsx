import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Badge, Button, Card, EmptyState, ErrorNote, Notice, PageHeader, Select, Spinner, TextArea, TextInput, diffTone } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import type { AnswerFeedback, CompanyPrep, InterviewQuestion, Job } from '../types.ts'

function QuestionCard({ q, onReview }: { q: InterviewQuestion; onReview?: (q: InterviewQuestion) => void }) {
  const [open, setOpen] = useState(false)
  const [mine, setMine] = useState('')
  const [fb, setFb] = useState<AnswerFeedback | null>(null)
  const [fbBusy, setFbBusy] = useState(false)
  const [fbErr, setFbErr] = useState<string | null>(null)
  async function getFeedback() {
    setFbBusy(true); setFbErr(null)
    try { setFb(await api.interviewFeedback(q.question, mine)) } catch (e) { setFbErr(e instanceof Error ? e.message : 'Feedback failed.') } finally { setFbBusy(false) }
  }
  return (
    <Card className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={diffTone(q.difficulty)}>{q.difficulty}</Badge>
        <Badge>{q.provenance === 'ai_generated' ? 'AI-generated practice question' : 'Practice question (not a company question)'}</Badge>
        {q.topic !== 'AI generated' && <Badge tone="accent">{q.topic}</Badge>}
      </div>
      <h3 className="font-medium">{q.question}</h3>
      <TextArea label="Practise: write your own answer first (stays in your browser unless you ask for AI feedback)" rows={3} value={mine} onChange={(e) => setMine(e.target.value)} maxLength={4000} />
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => { setOpen((o) => !o); if (!open) onReview?.(q) }} aria-expanded={open}>{open ? 'Hide model answer' : 'Show model answer'}</Button>
        <Button busy={fbBusy} disabled={mine.trim().length < 10} onClick={() => void getFeedback()}>Get AI feedback on my answer</Button>
      </div>
      {fbErr && <ErrorNote message={fbErr} />}
      {fb && (
        <div className="space-y-1 rounded-lg bg-soft p-3 text-sm">
          <p className="font-medium">{fb.overall}</p>
          {fb.strengths.length > 0 && <p><span className="font-medium">Good: </span>{fb.strengths.join(' · ')}</p>}
          {fb.improvements.length > 0 && <p><span className="font-medium">Improve: </span>{fb.improvements.join(' · ')}</p>}
          {fb.missing_points.length > 0 && <p><span className="font-medium">Could add: </span>{fb.missing_points.join(' · ')}</p>}
          <p className="text-xs text-muted">{fb.note} Your answer text was sent to the AI provider for this feedback.</p>
        </div>
      )}
      {open && (
        <div className="space-y-2 text-sm">
          <p><span className="font-medium">Model answer: </span>{q.answer}</p>
          <p><span className="font-medium">In simple words: </span>{q.simple_explanation}</p>
          <p><span className="font-medium">Example: </span>{q.example}</p>
          {q.follow_ups.length > 0 && <div><p className="font-medium">Possible follow-ups</p><ul className="list-disc pl-5">{q.follow_ups.map((f) => <li key={f}>{f}</li>)}</ul></div>}
          {q.related_topics.length > 0 && <p className="text-muted">Related: {q.related_topics.join(', ')}</p>}
        </div>
      )}
    </Card>
  )
}

export default function Interview() {
  const { state } = useLocation() as { state: { job?: Job } | null }
  const job = state?.job
  const [tab, setTab] = useState<'general' | 'job' | 'company'>(job ? 'job' : 'general')

  // general
  const [topics, setTopics] = useState<string[]>([])
  const [topic, setTopic] = useState('')
  const [general, setGeneral] = useState<InterviewQuestion[] | null>(null)
  const [genErr, setGenErr] = useState<string | null>(null)
  useEffect(() => {
    setGenErr(null)
    api.interviewGeneral(topic || undefined).then((r) => { setTopics(r.topics); setGeneral(r.questions) }).catch((e: unknown) => setGenErr(e instanceof Error ? e.message : 'Could not load questions.'))
  }, [topic])

  // job-specific
  const [jt, setJt] = useState(job?.title ?? '')
  const [jd, setJd] = useState(job?.description ?? '')
  const [jobQs, setJobQs] = useState<InterviewQuestion[] | null>(null)
  const [jobLabel, setJobLabel] = useState('')
  // company
  const [company, setCompany] = useState('')
  const [role, setRole] = useState('')
  const [prep, setPrep] = useState<CompanyPrep | null>(null)

  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const review = (q: InterviewQuestion) => { if (q.provenance === 'curated_practice') void api.reviewed(q.id, q.topic).catch(() => undefined) }

  async function genJob() {
    setBusy(true); setErr(null)
    try { const r = await api.interviewJob(jt, jd); setJobQs(r.questions); setJobLabel(r.label) } catch (e) { setErr(e instanceof Error ? e.message : 'Failed.') } finally { setBusy(false) }
  }
  async function genCompany() {
    setBusy(true); setErr(null)
    try { setPrep(await api.interviewCompany(company, role)) } catch (e) { setErr(e instanceof Error ? e.message : 'Failed.') } finally { setBusy(false) }
  }

  return (
    <div>
      <PageHeader title="Interview Preparation" subtitle="Practice with clear explanations. Every question shows where it comes from, so you always know what is verified and what is AI-generated." />
      <div className="mb-5 flex flex-wrap gap-2" role="tablist">
        {([['general', 'General questions'], ['job', 'For a specific job'], ['company', 'For a company']] as const).map(([k, l]) => (
          <Button key={k} role="tab" aria-selected={tab === k} variant={tab === k ? 'primary' : 'secondary'} onClick={() => setTab(k)}>{l}</Button>
        ))}
      </div>
      {err && <div className="mb-4"><ErrorNote message={err} /></div>}

      {tab === 'general' && (
        <div className="space-y-4">
          <div className="max-w-xs"><Select label="Topic" value={topic} onChange={setTopic} options={[{ value: '', label: 'All topics' }, ...topics.map((t) => ({ value: t, label: t }))]} /></div>
          {genErr && <ErrorNote message={genErr} />}
          {!general && !genErr && <Spinner />}
          {general?.map((q) => <QuestionCard key={q.id} q={q} onReview={review} />)}
          {general && general.length === 0 && <EmptyState title="No questions for this topic" text="Pick another topic." />}
        </div>
      )}

      {tab === 'job' && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <TextInput label="Job title" value={jt} onChange={(e) => setJt(e.target.value)} />
            <TextArea label="Job description" rows={8} value={jd} onChange={(e) => setJd(e.target.value)} placeholder="Choose “Prepare” on a job in Job Discovery, or paste a description here." />
            <Button variant="primary" busy={busy} disabled={!jt.trim() || jd.trim().length < 30} onClick={() => void genJob()}>Generate practice questions</Button>
          </Card>
          {jobQs && <Notice tone="accent">{jobLabel}</Notice>}
          {jobQs?.map((q) => <QuestionCard key={q.id} q={q} />)}
          {!jobQs && !busy && <EmptyState title="No questions generated yet" text="These questions are created by AI from the job description. They are practice material, not real questions from the employer." />}
        </div>
      )}

      {tab === 'company' && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2"><TextInput label="Company" value={company} onChange={(e) => setCompany(e.target.value)} placeholder="e.g. TCS" /><TextInput label="Role" value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g. Software Engineer" /></div>
            <Button variant="primary" busy={busy} disabled={!company.trim() || !role.trim()} onClick={() => void genCompany()}>Prepare</Button>
          </Card>
          {prep && (
            <>
              <Card className="space-y-2"><h2 className="font-semibold">1. Verified historical questions</h2><p className="text-sm text-muted">{prep.verified_note}</p></Card>
              <Card className="space-y-2"><h2 className="font-semibold">2. Community-reported questions</h2><p className="text-sm text-muted">{prep.community_note}</p></Card>
              <Card className="space-y-2"><h2 className="font-semibold">3. Commonly reported topics</h2><p className="text-sm text-muted">{prep.commonly_reported_note}</p>{prep.commonly_reported_topics.length > 0 && <div className="flex flex-wrap gap-1.5">{prep.commonly_reported_topics.map((t) => <Badge key={t} tone="accent">{t}</Badge>)}</div>}</Card>
              <h2 className="font-semibold">4. AI-generated practice questions</h2>
              <Notice>{prep.label}</Notice>
              {prep.ai_error && <ErrorNote message={prep.ai_error} />}
              {prep.questions.map((q) => <QuestionCard key={q.id} q={q} />)}
            </>
          )}
        </div>
      )}
    </div>
  )
}
