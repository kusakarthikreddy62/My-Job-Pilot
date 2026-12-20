import { Copy, Download, Upload } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Badge, Button, Card, EmptyState, ErrorNote, Notice, PageHeader, TextArea, TextInput } from '../components/ui.tsx'
import { api, downloadFile } from '../lib/api.ts'
import { applySuggestions } from '../lib/format.ts'
import type { Job, ResumeAnalysis } from '../types.ts'

const MAX_MB = 5
const chips = (items: string[], tone: 'ok' | 'danger' | 'warn' | 'neutral') =>
  items.length ? <div className="flex flex-wrap gap-1.5">{items.map((s) => <Badge key={s} tone={tone}>{s}</Badge>)}</div> : <p className="text-sm text-muted">None found.</p>

export default function Resume() {
  const { state } = useLocation() as { state: { job?: Job } | null }
  const job = state?.job
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState(job?.title ?? '')
  const [jd, setJd] = useState(job?.description ?? '')
  const [extra, setExtra] = useState('')
  const [useAi, setUseAi] = useState(false)
  const [consent, setConsent] = useState(false)
  const [histMsg, setHistMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [res, setRes] = useState<ResumeAnalysis | null>(null)
  const [accepted, setAccepted] = useState<Set<number>>(new Set())
  const [draft, setDraft] = useState('')
  const [runs, setRuns] = useState<{ title: string; score: number }[]>([])
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!res) return
    setDraft(applySuggestions(res.resume_text, res.suggestions.filter((_, i) => accepted.has(i))))
  }, [res, accepted])

  const jdTooShort = jd.trim().length < 30
  const fileProblem = useMemo(() => {
    if (!file) return null
    if (!/\.(pdf|docx|txt)$/i.test(file.name)) return 'Please choose a PDF, DOCX or TXT file.'
    if (file.size === 0) return 'This file is empty.'
    if (file.size > MAX_MB * 1024 * 1024) return `This file is larger than ${MAX_MB} MB.`
    return null
  }, [file])

  async function analyze() {
    if (!file || fileProblem) return
    setBusy(true); setError(null)
    const fd = new FormData()
    fd.append('file', file); fd.append('job_description', jd); fd.append('job_title', title)
    fd.append('extra_info', extra); fd.append('use_ai', String(useAi)); fd.append('ai_consent', String(useAi && consent))
    try {
      const r = await api.analyzeResume(fd)
      setRes(r); setAccepted(new Set())
      setRuns((p) => [...p, { title: title || 'Pasted job description', score: r.score }])
    } catch (e) { setError(e instanceof Error ? e.message : 'Analysis failed.') } finally { setBusy(false) }
  }

  const toggle = (i: number) => setAccepted((s) => { const n = new Set(s); if (n.has(i)) n.delete(i); else n.add(i); return n })
  async function copy() {
    try { await navigator.clipboard.writeText(draft); setCopied(true); window.setTimeout(() => setCopied(false), 2000) } catch { setError('Copy is not available in this browser. Select the text and copy manually.') }
  }
  function downloadTxt() {
    const url = URL.createObjectURL(new Blob([draft], { type: 'text/plain' }))
    const a = document.createElement('a'); a.href = url; a.download = 'improved-resume-draft.txt'; a.click(); URL.revokeObjectURL(url)
  }
  async function downloadDocx() {
    try { await downloadFile('/api/resume/export-docx', 'improved-resume-draft.docx', { method: 'POST', body: JSON.stringify({ text: draft }) }) } catch (e) { setError(e instanceof Error ? e.message : 'Could not create the Word file.') }
  }

  return (
    <div>
      <PageHeader title="Resume Analyzer" subtitle="See how your resume lines up with a specific job and what to improve. We only reword what is already true in your resume." />
      <div className="mb-4 flex flex-wrap items-center gap-3 text-sm text-muted">
        <span>Only the job title, score and date of each analysis are saved. Your resume is never stored.</span>
        <Button variant="ghost" onClick={() => void api.deleteResumeHistory().then((r) => setHistMsg(`Deleted ${r.deleted} saved analysis summaries.`)).catch((e: unknown) => setHistMsg(e instanceof Error ? e.message : 'Could not delete.'))}>Delete my analysis history</Button>
        {histMsg && <span role="status">{histMsg}</span>}
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="space-y-4">
          <div>
            <label htmlFor="resume-file" className="mb-1 block text-sm font-medium">1. Your resume (PDF, DOCX or TXT, up to {MAX_MB} MB)</label>
            <input id="resume-file" type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-accent-soft file:px-3 file:py-2 file:text-accent" />
            {fileProblem && <p className="mt-1 text-sm text-danger">{fileProblem}</p>}
            <p className="mt-1 text-xs text-muted">Your file is read in memory and is not stored.</p>
          </div>
          <TextInput label="2. Job title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Junior Python Developer" />
          <TextArea label="Job description (selected from Job Discovery, or paste it)" rows={8} value={jd} onChange={(e) => setJd(e.target.value)} />
          {jdTooShort && jd.length > 0 && <p className="text-sm text-warn">Add a few more sentences so the comparison is meaningful.</p>}
          <TextArea label="Anything true that is missing from your resume? (optional)" rows={3} value={extra} onChange={(e) => setExtra(e.target.value)} placeholder="e.g. I completed a 2-month Django course project on …" />
          <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={useAi} onChange={(e) => { setUseAi(e.target.checked); if (!e.target.checked) setConsent(false) }} className="mt-1" />Also ask AI for rewording suggestions (optional)</label>
          {useAi && (
            <div className="rounded-lg border border-line p-3"><label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1" /><span>I agree that the <strong>text of my resume and the job description will be sent to Google’s Gemini AI service</strong> to create suggestions. Without this, the analysis runs on our server only and nothing is sent to the AI provider.</span></label></div>
          )}
          <Button variant="primary" busy={busy} disabled={!file || !!fileProblem || jdTooShort || (useAi && !consent)} onClick={() => void analyze()}><Upload className="h-4 w-4" aria-hidden />Analyze resume</Button>
          {error && <ErrorNote message={error} />}
        </Card>

        <div className="space-y-4">
          {!res && <EmptyState title="No analysis yet" text="Upload your resume and choose a job. You can run the same resume against several jobs and compare the scores." />}
          {res && (
            <>
              <Card>
                <div className="flex items-center gap-4">
                  <div className="grid h-20 w-20 shrink-0 place-items-center rounded-full border-4 border-accent text-xl font-semibold" aria-label={`Estimated alignment ${res.score} out of 100`}>{res.score}</div>
                  <div><p className="font-semibold">Estimated alignment with this job</p><p className="text-sm text-muted">{res.score_basis}</p></div>
                </div>
                <div className="mt-3"><Notice>{res.disclaimer}</Notice></div>
              </Card>
              <Card className="space-y-3">
                <h2 className="font-semibold">Skills</h2>
                <div><p className="mb-1 text-sm font-medium">Matching</p>{chips(res.matching_skills, 'ok')}</div>
                <div><p className="mb-1 text-sm font-medium">Missing from your resume</p>{chips(res.missing_skills, 'danger')}</div>
                <div><p className="mb-1 text-sm font-medium">Listed, but needs stronger evidence (not shown in a project or experience line)</p>{chips(res.skills_needing_evidence, 'warn')}</div>
                <div><p className="mb-1 text-sm font-medium">Other keywords in the job text you don’t use</p>{chips(res.missing_keywords, 'neutral')}</div>
                <p className="text-xs text-muted">“Missing” means not mentioned. Add a skill only if you genuinely have it.</p>
              </Card>
              <Card>
                <h2 className="mb-2 font-semibold">What we found in your resume</h2>
                {Object.keys(res.extracted).length === 0 ? <p className="mb-2 text-sm text-muted">No clear sections were detected.</p> : (
                  <dl className="mb-3 space-y-2 text-sm">{Object.entries(res.extracted).map(([k, lines]) => (
                    <div key={k}><dt className="font-medium capitalize">{k}</dt><dd className="text-muted">{lines.slice(0, 4).join(' · ')}{lines.length > 4 ? ' …' : ''}</dd></div>
                  ))}</dl>
                )}
                {res.missing_information.length > 0 && <div className="mb-3"><p className="text-sm font-medium">Missing information (add only what is true)</p><ul className="list-disc pl-5 text-sm text-muted">{res.missing_information.map((m) => <li key={m}>{m}</li>)}</ul></div>}
                <h3 className="mb-2 font-medium">Structure and readability</h3>
                <p className="mb-2 flex flex-wrap gap-1.5 text-sm">{Object.entries(res.sections_found).map(([k, v]) => <Badge key={k} tone={v ? 'ok' : 'warn'}>{k}: {v ? 'found' : 'not found'}</Badge>)}</p>
                {res.formatting_issues.length === 0 ? <p className="text-sm text-muted">No formatting issues detected.</p> : <ul className="list-disc space-y-1 pl-5 text-sm">{res.formatting_issues.map((x) => <li key={x}>{x}</li>)}</ul>}
              </Card>
              <Card className="space-y-3">
                <h2 className="font-semibold">Suggested improvements</h2>
                {res.ai_note && <Notice>{res.ai_note}</Notice>}
                {!res.ai_used && <p className="text-sm text-muted">AI suggestions were not requested, so nothing was sent to an AI service.</p>}
                {res.ai_used && res.suggestions.length === 0 && !res.ai_note && <p className="text-sm text-muted">No safe rewording suggestions were produced.</p>}
                {res.suggestions.map((s, i) => (
                  <div key={i} className="space-y-1.5 rounded-lg border border-line p-3 text-sm">
                    <p><span className="font-medium">Now:</span> {s.existing}</p>
                    <p><span className="font-medium">Suggested:</span> {s.suggested}</p>
                    <p className="text-muted"><span className="font-medium text-fg">Why:</span> {s.why}</p>
                    {s.requirement && <p className="text-muted"><span className="font-medium text-fg">Job requirement:</span> {s.requirement}</p>}
                    {s.warning && <Notice>{s.warning}</Notice>}
                    <label className="flex items-center gap-2"><input type="checkbox" checked={accepted.has(i)} onChange={() => toggle(i)} />Use this in my draft</label>
                  </div>
                ))}
              </Card>
              <Card className="space-y-3">
                <h2 className="font-semibold">Your editable draft</h2>
                <TextArea label="Draft (edit freely, then copy or download)" rows={12} value={draft} onChange={(e) => setDraft(e.target.value)} />
                <div className="flex gap-2"><Button onClick={() => void copy()}><Copy className="h-4 w-4" aria-hidden />{copied ? 'Copied' : 'Copy'}</Button><Button onClick={() => void downloadDocx()}><Download className="h-4 w-4" aria-hidden />Download Word (.docx)</Button><Button onClick={downloadTxt}><Download className="h-4 w-4" aria-hidden />Download .txt</Button></div>
                <p className="text-xs text-muted">The Word file is a simple, clean layout. Copy the text into your own template if you want to keep your design.</p>
              </Card>
            </>
          )}
          {runs.length > 1 && (
            <Card><h2 className="mb-2 font-semibold">Compared in this session</h2><ul className="space-y-1 text-sm">{runs.map((r, i) => <li key={i} className="flex justify-between"><span>{r.title}</span><span className="font-medium">{r.score}</span></li>)}</ul></Card>
          )}
        </div>
      </div>
    </div>
  )
}
