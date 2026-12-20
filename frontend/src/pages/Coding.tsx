import { CheckCircle2 } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Badge, Button, Card, EmptyState, ErrorNote, Notice, PageHeader, Select, Spinner, diffTone } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import type { CodingMeta, CodingProblem, CodingProgress } from '../types.ts'

function Problem({ p, onSolved }: { p: CodingProblem; onSolved: () => void }) {
  const [hints, setHints] = useState(0)
  const [sol, setSol] = useState<CodingProblem | null>(null)
  const [lang, setLang] = useState<'java' | 'python'>('java')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [markBusy, setMarkBusy] = useState(false)
  const [locallySolved, setLocallySolved] = useState(false)

  async function reveal() {
    setBusy(true); setErr(null)
    try { setSol(await api.codingSolution(p.id)) } catch (e) { setErr(e instanceof Error ? e.message : 'Could not load the solution.') } finally { setBusy(false) }
  }
  async function mark(solved: boolean) {
    if (markBusy || locallySolved || p.solved) return
    setMarkBusy(true)
    try {
      await api.codingMark(p.id, solved)
      setLocallySolved(true)
      onSolved()
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not save progress.')
    } finally {
      setMarkBusy(false)
    }
  }

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><Badge tone={diffTone(p.difficulty)}>{p.difficulty}</Badge><Badge tone="accent">{p.topic}</Badge>{(p.solved || locallySolved) && <Badge tone="ok">Solved</Badge>}</div>
      <h2 className="text-lg font-semibold">{p.title}</h2>
      <p className="text-sm">{p.statement}</p>
      <div className="space-y-2">{p.examples.map((e, i) => (
        <pre key={i} className="overflow-auto whitespace-pre-wrap rounded-lg bg-soft p-3 text-xs">Input:  {e.input}{'\n'}Output: {e.output}{e.note ? `\nNote:   ${e.note}` : ''}</pre>
      ))}</div>
      {p.test_cases && p.test_cases.length > 0 && (
        <div><p className="text-sm font-medium">Test cases to check your solution</p>
          <ul className="mt-1 space-y-1 text-xs">{p.test_cases.map((t, i) => <li key={i}><code className="rounded bg-soft px-1.5 py-0.5">{t.input}</code> → <code className="rounded bg-soft px-1.5 py-0.5">{t.expected}</code></li>)}</ul>
        </div>
      )}
      <div><p className="text-sm font-medium">Constraints</p><ul className="list-disc pl-5 text-sm text-muted">{p.constraints.map((c) => <li key={c}>{c}</li>)}</ul></div>

      <div className="space-y-2">
        {p.hints.slice(0, hints).map((h, i) => <p key={i} className="rounded-lg bg-accent-soft px-3 py-2 text-sm text-accent">Hint {i + 1}: {h}</p>)}
        {hints < p.hints.length && <Button onClick={() => setHints((n) => n + 1)}>{hints === 0 ? 'Show a hint' : 'Show another hint'}</Button>}
      </div>

      {err && <ErrorNote message={err} />}
      {!sol ? (
        <div className="space-y-2 border-t border-line pt-4">
          <p className="text-sm text-muted">Try the problem on your own first. Solutions stay hidden until you ask for them.</p>
          <div className="flex flex-wrap gap-2"><Button busy={busy} onClick={() => void reveal()}>I’ve tried — show the solution</Button><Button variant="ghost" busy={markBusy} disabled={locallySolved || p.solved} onClick={() => void mark(true)}><CheckCircle2 className="h-4 w-4" aria-hidden />I solved it</Button></div>
        </div>
      ) : (
        <div className="space-y-3 border-t border-line pt-4">
          <div className="flex gap-2" role="tablist">{(['java', 'python'] as const).map((l) => <Button key={l} role="tab" aria-selected={lang === l} variant={lang === l ? 'primary' : 'secondary'} onClick={() => setLang(l)}>{l === 'java' ? 'Java' : 'Python'}</Button>)}</div>
          <pre className="overflow-auto rounded-lg bg-soft p-3 text-xs leading-relaxed"><code>{sol[lang]}</code></pre>
          <p className="text-sm"><span className="font-medium">Explanation: </span>{sol.explanation}</p>
          <p className="text-xs text-muted">These solutions were checked against these test cases when the content was built. This site does not run or grade the code you write.</p>
          <p className="text-sm"><span className="font-medium">Time: </span>{sol.time} · <span className="font-medium">Space: </span>{sol.space}</p>
          {p.similar.length > 0 && <p className="text-sm text-muted">Similar problems to practise: {p.similar.join(', ')}</p>}
          <Button busy={markBusy} disabled={locallySolved || p.solved} onClick={() => void mark(true)}><CheckCircle2 className="h-4 w-4" aria-hidden />Mark as solved</Button>
        </div>
      )}
    </Card>
  )
}

export default function Coding() {
  const [meta, setMeta] = useState<CodingMeta | null>(null)
  const [f, setF] = useState({ topic: '', difficulty: '', company: '' })
  const [list, setList] = useState<CodingProblem[] | null>(null)
  const [progress, setProgress] = useState<CodingProgress[]>([])
  const [openId, setOpenId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try { setList(await api.codingList(f)) } catch (e) { setError(e instanceof Error ? e.message : 'Could not load problems.') }
  }, [f])
  const loadProgress = useCallback(() => { void api.codingProgress().then(setProgress).catch(() => undefined) }, [])
  useEffect(() => { void api.codingMeta().then(setMeta).catch(() => undefined); loadProgress() }, [loadProgress])
  useEffect(() => { void load() }, [load])

  const open = list?.find((p) => p.id === openId)
  return (
    <div>
      <PageHeader title="Coding Practice" subtitle="Placement-style problems with Java and Python solutions. Attempt first, then reveal the solution." />
      <Card className="mb-4"><div className="grid gap-3 sm:grid-cols-3">
        <Select label="Topic" value={f.topic} onChange={(v) => setF({ ...f, topic: v })} options={[{ value: '', label: 'All topics' }, ...(meta?.topics ?? []).map((t) => ({ value: t, label: t }))]} />
        <Select label="Difficulty" value={f.difficulty} onChange={(v) => setF({ ...f, difficulty: v })} options={[{ value: '', label: 'Any' }, { value: 'Easy', label: 'Easy' }, { value: 'Medium', label: 'Medium' }, { value: 'Hard', label: 'Hard' }]} />
        <Select label="Company focus" value={f.company} onChange={(v) => setF({ ...f, company: v })} options={[{ value: '', label: 'No filter' }, ...Object.keys(meta?.companies ?? {}).map((c) => ({ value: c, label: c }))]} />
      </div>{f.company && meta && <div className="mt-3"><Notice tone="accent">{meta.company_note}</Notice></div>}</Card>
      {progress.length > 0 && (
        <div className="mb-4 flex flex-wrap gap-2" aria-label="Topic progress">{progress.map((t) => <Badge key={t.topic} tone={t.solved === t.total ? 'ok' : 'neutral'}>{t.topic}: {t.solved}/{t.total}</Badge>)}</div>
      )}
      {error && <ErrorNote message={error} onRetry={() => void load()} />}
      {!list && !error && <Spinner />}
      {list && list.length === 0 && <EmptyState title="No problems match" text="Try removing a filter." />}
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <div className="space-y-2">{list?.map((p) => (
          <button key={p.id} onClick={() => setOpenId(p.id)} aria-current={openId === p.id} className={`w-full rounded-xl border p-3 text-left transition ${openId === p.id ? 'border-accent bg-accent-soft' : 'border-line bg-surface hover:bg-soft'}`}>
            <p className="text-sm font-medium">{p.title}{p.solved && ' ✓'}</p>
            <p className="mt-1 flex gap-2 text-xs text-muted"><span>{p.topic}</span><span>·</span><span>{p.difficulty}</span></p>
          </button>
        ))}</div>
        <div>{open ? <Problem key={open.id} p={open} onSolved={() => { void load(); loadProgress() }} /> : list && list.length > 0 && <EmptyState title="Choose a problem" text="Select a problem from the list to read it and try it." />}</div>
      </div>
    </div>
  )
}
