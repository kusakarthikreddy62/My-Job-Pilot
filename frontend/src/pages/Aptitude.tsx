import { useCallback, useEffect, useRef, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge, Button, Card, EmptyState, ErrorNote, Notice, PageHeader, Select, diffTone } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import { percent } from '../lib/format.ts'
import type { AptitudeHistory, AptitudeQuestion, AptitudeResult } from '../types.ts'

const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

export default function Aptitude() {
  const [cats, setCats] = useState<string[]>([])
  const [topics, setTopics] = useState<string[]>([])
  const [companies, setCompanies] = useState<string[]>([])
  const [note, setNote] = useState('')
  const [cfg, setCfg] = useState({ category: '', topic: '', difficulty: '', company: '', n: '10', timed: 'yes' })
  const [session, setSession] = useState<{ id: string; qs: AptitudeQuestion[] } | null>(null)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [idx, setIdx] = useState(0)
  const [left, setLeft] = useState<number | null>(null)
  const [result, setResult] = useState<AptitudeResult | null>(null)
  const [hist, setHist] = useState<AptitudeHistory | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const submittingRef = useRef(false)
  const answersRef = useRef(answers)
  answersRef.current = answers

  const loadHist = useCallback(() => { void api.aptitudeHistory().then(setHist).catch(() => undefined) }, [])
  useEffect(() => {
    void api.aptitudeMeta().then((m) => { setCats(m.categories); setTopics(m.topics); setCompanies(Object.keys(m.companies)); setNote(m.company_note) }).catch(() => undefined)
    loadHist()
  }, [loadHist])

  const submit = useCallback(async () => {
    if (!session || submittingRef.current) return
    submittingRef.current = true
    setBusy(true); setError(null)
    try {
      setResult(await api.aptitudeSubmit(session.id, answersRef.current))
      setSession(null); setLeft(null); loadHist()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not submit. Your answers are still here, try again.') } finally {
      submittingRef.current = false
      setBusy(false)
    }
  }, [session, loadHist])

  useEffect(() => {
    if (!session || cfg.timed !== 'yes') {
      setLeft(null)
      return
    }
    setLeft(90)
  }, [idx, session, cfg.timed])

  useEffect(() => {
    if (left === null || !session) return
    if (left <= 0) { void submit(); return }
    const t = window.setTimeout(() => setLeft((s) => (s === null ? s : s - 1)), 1000)
    return () => window.clearTimeout(t)
  }, [left, session, submit])

  async function start() {
    setBusy(true); setError(null); setResult(null)
    try {
      const r = await api.aptitudeQuestions({ category: cfg.category || undefined, topic: cfg.topic || undefined, difficulty: cfg.difficulty || undefined, company: cfg.company || undefined, n: Number(cfg.n) })
      if (r.questions.length === 0) { setError('No questions match these filters. Try fewer filters.'); return }
      setSession({ id: r.session_id, qs: r.questions }); setAnswers({}); setIdx(0)
      submittingRef.current = false
      setLeft(cfg.timed === 'yes' ? 90 : null)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not start the test.') } finally { setBusy(false) }
  }

  const q = session?.qs[idx]
  return (
    <div>
      <PageHeader title="Aptitude Practice" subtitle="Topic-wise questions with step-by-step explanations and shortcuts. Every answer is checked on the server." />
      {error && <div className="mb-4"><ErrorNote message={error} /></div>}

      {!session && (
        <Card className="mb-5 space-y-3">
          <h2 className="font-semibold">Start a practice test</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Select label="Category" value={cfg.category} onChange={(v) => setCfg({ ...cfg, category: v })} options={[{ value: '', label: 'All' }, ...cats.map((c) => ({ value: c, label: c }))]} />
            <Select label="Topic" value={cfg.topic} onChange={(v) => setCfg({ ...cfg, topic: v })} options={[{ value: '', label: 'All topics' }, ...topics.map((t) => ({ value: t, label: t }))]} />
            <Select label="Difficulty" value={cfg.difficulty} onChange={(v) => setCfg({ ...cfg, difficulty: v })} options={[{ value: '', label: 'Any' }, { value: 'Easy', label: 'Easy' }, { value: 'Medium', label: 'Medium' }, { value: 'Hard', label: 'Hard' }]} />
            <Select label="Company-style mix" value={cfg.company} onChange={(v) => setCfg({ ...cfg, company: v })} options={[{ value: '', label: 'None' }, ...companies.map((c) => ({ value: c, label: c }))]} />
            <Select label="Questions" value={cfg.n} onChange={(v) => setCfg({ ...cfg, n: v })} options={['5', '10', '20'].map((v) => ({ value: v, label: v }))} />
            <Select label="Timer" value={cfg.timed} onChange={(v) => setCfg({ ...cfg, timed: v })} options={[{ value: 'yes', label: 'Timed (90 s each)' }, { value: 'no', label: 'No timer' }]} />
          </div>
          {cfg.company && <Notice tone="accent">{note}</Notice>}
          <Button variant="primary" busy={busy} onClick={() => void start()}>Start</Button>
        </Card>
      )}

      {session && q && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-muted">Question {idx + 1} of {session.qs.length} · answered {Object.keys(answers).length}</p>
            <div className="flex items-center gap-2"><Badge tone={diffTone(q.difficulty)}>{q.difficulty}</Badge><Badge>{q.topic}</Badge>{left !== null && <Badge tone={left < 30 ? 'danger' : 'accent'}>⏱ {fmt(left)}</Badge>}</div>
          </div>
          <p className="text-base font-medium">{q.question}</p>
          <div role="radiogroup" aria-label="Answer options" className="space-y-2">
            {q.options.map((o, i) => (
              <label key={i} className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm ${answers[q.id] === i ? 'border-accent bg-accent-soft' : 'border-line hover:bg-soft'}`}>
                <input type="radio" name={q.id} checked={answers[q.id] === i} onChange={() => setAnswers({ ...answers, [q.id]: i })} />{o}
              </label>
            ))}
          </div>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Jump to question">
            {session.qs.map((x, i) => (
              <button key={x.id} onClick={() => setIdx(i)} aria-label={`Question ${i + 1}${answers[x.id] !== undefined ? ', answered' : ''}`} aria-current={i === idx}
                className={`h-8 w-8 rounded-md border text-xs ${i === idx ? 'border-accent bg-accent text-on-accent' : answers[x.id] !== undefined ? 'border-line bg-accent-soft text-accent' : 'border-line hover:bg-soft'}`}>{i + 1}</button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button disabled={idx === 0} onClick={() => setIdx(idx - 1)}>Previous</Button>
            <Button disabled={idx === session.qs.length - 1} onClick={() => setIdx(idx + 1)}>Next</Button>
            <Button variant="primary" busy={busy} disabled={Object.keys(answers).length === 0} onClick={() => void submit()}>Submit test</Button>
          </div>
        </Card>
      )}

      {result && (
        <div className="space-y-3">
          <Card><p className="text-lg font-semibold">Score: {result.correct} / {result.total} ({percent(result.correct, result.total)}%)</p><p className="text-sm text-muted">Only questions you answered are counted.</p></Card>
          {result.results.map((r) => (
            <Card key={r.id} className="space-y-2">
              <div className="flex items-center gap-2"><Badge tone={r.is_correct ? 'ok' : 'danger'}>{r.is_correct ? 'Correct' : 'Incorrect'}</Badge><Badge>{r.category}</Badge></div>
              <p className="font-medium">{r.question}</p>
              <p className="text-sm">Your answer: {r.options[r.chosen]} {!r.is_correct && <>· Correct answer: <span className="font-medium">{r.options[r.correct_index]}</span></>}</p>
              <p className="text-sm"><span className="font-medium">Explanation: </span>{r.explanation}</p>
              {r.shortcut && <p className="text-sm text-muted"><span className="font-medium text-fg">Shortcut: </span>{r.shortcut}</p>}
              {r.similar.length > 0 && <p className="text-xs text-muted">Similar practice: {r.similar.join('; ')}</p>}
            </Card>
          ))}
        </div>
      )}

      <div className="mt-8">
        <h2 className="mb-3 font-semibold">Your progress</h2>
        {!hist || hist.total_attempted === 0 ? <EmptyState title="No practice history yet" text="Finish a test and your accuracy by category will appear here." /> : (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <p className="mb-2 text-sm font-medium">Accuracy by category (%)</p>
              <div className="h-56" role="img" aria-label="Bar chart of accuracy by category">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={hist.by_category.map((c) => ({ name: c.category.split(' ')[0], accuracy: percent(c.correct, c.attempted) }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" /><XAxis dataKey="name" stroke="var(--muted)" fontSize={12} /><YAxis domain={[0, 100]} stroke="var(--muted)" fontSize={12} />
                    <Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', color: 'var(--fg)' }} /><Bar dataKey="accuracy" fill="var(--accent)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card><p className="mb-2 text-sm font-medium">Recent tests</p><ul className="space-y-1 text-sm">{hist.sessions.map((s) => <li key={s.session_id} className="flex justify-between"><span>{new Date(s.at).toLocaleString()}</span><span className="font-medium">{s.correct}/{s.total}</span></li>)}</ul></Card>
          </div>
        )}
      </div>
    </div>
  )
}
