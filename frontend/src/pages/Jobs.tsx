import { Bookmark, BookmarkCheck, CheckCircle2, ExternalLink, FileText, GraduationCap, Link2, MapPin, Search } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge, Button, Card, EmptyState, ErrorNote, PageHeader, Select, Spinner, TextInput } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import { label, timeAgo } from '../lib/format.ts'
import type { Job, JobSearchResult, LinkStatus, SavedJob } from '../types.ts'

const EMPTY = { q: '', location: '', skill: '', company: '', job_type: '', work_mode: '', experience: '', source: '', posted_within: '', exclude_expired: '' }
type Filters = typeof EMPTY

function JobCard({ job, saved, onSave, onApplied }: { job: Job; saved: SavedJob | undefined; onSave: (j: Job) => void; onApplied: (j: Job) => void }) {
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const [link, setLink] = useState<LinkStatus | null>(null)
  const [checking, setChecking] = useState(false)
  const posted = timeAgo(job.posted_at)
  const checked = timeAgo(job.last_checked)

  async function check() {
    setChecking(true)
    try {
      setLink(await api.checkLink(job.url))
    } catch {
      setLink({ status: 'unknown', detail: 'Could not check the link right now.' })
    } finally {
      setChecking(false)
    }
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-base font-semibold leading-snug">{job.title}</h3>
          <p className="text-sm text-muted">{job.company}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone="accent">{job.source}</Badge>
          {job.possibly_expired && <Badge tone="warn">May be expired</Badge>}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
        {job.location && <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" aria-hidden />{job.location}</span>}
        {job.work_mode && <span>{label(job.work_mode)}</span>}
        {job.job_type && <span>{label(job.job_type)}</span>}
        {job.experience && <span>{label(job.experience)} level</span>}
        {job.salary_text && <span>{job.salary_text}</span>}
        {posted && <span>Posted {posted}</span>}
        {checked && <span>Last checked {checked}</span>}
      </div>

      {job.skills.length > 0 && (
        <div className="flex flex-wrap gap-1.5">{job.skills.slice(0, 8).map((s) => <Badge key={s}>{s}</Badge>)}</div>
      )}
      {job.also_listed_on && job.also_listed_on.length > 0 && <p className="text-xs text-muted">Also listed on: {job.also_listed_on.join(', ')}</p>}

      {open && <p className="max-h-60 overflow-auto whitespace-pre-line rounded-lg bg-soft p-3 text-sm">{job.description || 'No description was provided by the source.'}</p>}
      {link && <p className={`text-sm ${link.status === 'ok' ? 'text-ok' : link.status === 'expired' ? 'text-danger' : 'text-muted'}`}>{link.detail}</p>}

      <div className="flex flex-wrap gap-2 border-t border-line pt-3">
        <Button onClick={() => setOpen((o) => !o)}>{open ? 'Hide details' : 'View details'}</Button>
        <a href={job.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-9 items-center gap-2 rounded-lg bg-accent px-3.5 py-1.5 text-sm font-medium text-on-accent hover:opacity-90">
          Apply on {job.source} <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        </a>
        <Button onClick={() => onSave(job)}>{saved ? <><BookmarkCheck className="h-4 w-4" aria-hidden />Saved</> : <><Bookmark className="h-4 w-4" aria-hidden />Save</>}</Button>
        <Button onClick={() => onApplied(job)}><CheckCircle2 className="h-4 w-4" aria-hidden />I applied</Button>
        <Button variant="ghost" onClick={() => void check()} busy={checking}><Link2 className="h-4 w-4" aria-hidden />Check link</Button>
        <Button variant="ghost" onClick={() => nav('/resume', { state: { job } })}><FileText className="h-4 w-4" aria-hidden />Match my resume</Button>
        <Button variant="ghost" onClick={() => nav('/interview', { state: { job } })}><GraduationCap className="h-4 w-4" aria-hidden />Prepare</Button>
      </div>
    </Card>
  )
}

export default function Jobs() {
  const [f, setF] = useState<Filters>(EMPTY)
  const [result, setResult] = useState<JobSearchResult | null>(null)
  const [saved, setSaved] = useState<SavedJob[]>([])
  const [tab, setTab] = useState<'search' | 'saved'>('search')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  const savedByKey = useMemo(() => new Map(saved.map((s) => [s.dedupe_key, s])), [saved])
  const set = (k: keyof Filters) => (v: string) => setF((p) => ({ ...p, [k]: v }))

  const run = useCallback(async (filters: Filters, page = 1) => {
    setLoading(true)
    setError(null)
    try {
      setResult(await api.searchJobs({ ...filters, page: String(page) }))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Search failed.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void api.savedJobs().then(setSaved).catch(() => undefined)
    void api.getPrefs().then((p) => {
      if (p.keywords || p.location) {
        const init = { ...EMPTY, q: p.keywords, location: p.location, experience: p.experience, job_type: p.job_type, work_mode: p.work_mode }
        setF(init)
        void run(init)
      }
    }).catch(() => undefined)
  }, [run])

  const flash = (m: string) => { setToast(m); window.setTimeout(() => setToast(null), 3500) }

  async function toggleSave(job: Job) {
    try {
      const existing = savedByKey.get(job.dedupe_key)
      if (existing) {
        await api.unsaveJob(existing.id)
        setSaved((s) => s.filter((x) => x.id !== existing.id))
        flash('Removed from saved jobs.')
      } else {
        const row = await api.saveJob(job)
        setSaved((s) => [row, ...s])
        flash('Saved. It also appears in your Applications tracker.')
      }
    } catch (e) {
      flash(e instanceof Error ? e.message : 'Could not save.')
    }
  }
  async function applied(job: Job) {
    try {
      await api.markApplied(job)
      void api.savedJobs().then(setSaved)
      flash('Added to your tracker as “Applied”. Remember to finish the application on the employer’s site.')
    } catch (e) {
      flash(e instanceof Error ? e.message : 'Could not update the tracker.')
    }
  }

  const list: Job[] = tab === 'saved' ? (saved as unknown as Job[]) : (result?.jobs ?? [])

  return (
    <div>
      <PageHeader title="Job Discovery" subtitle="Real listings from authorized job sources. You finish each application on the original site; My Job Pilot never applies for you." />

      <div className="mb-4 flex gap-2" role="tablist">
        <Button variant={tab === 'search' ? 'primary' : 'secondary'} role="tab" aria-selected={tab === 'search'} onClick={() => setTab('search')}>Search</Button>
        <Button variant={tab === 'saved' ? 'primary' : 'secondary'} role="tab" aria-selected={tab === 'saved'} onClick={() => setTab('saved')}>Saved ({saved.length})</Button>
      </div>

      {tab === 'search' && (
        <Card className="mb-5">
          <form onSubmit={(e) => { e.preventDefault(); void run(f) }} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <TextInput label="Job title or keywords" value={f.q} onChange={(e) => set('q')(e.target.value)} placeholder="e.g. Python developer" />
            <TextInput label="Location" value={f.location} onChange={(e) => set('location')(e.target.value)} placeholder="e.g. Hyderabad" />
            <TextInput label="Skill" value={f.skill} onChange={(e) => set('skill')(e.target.value)} placeholder="e.g. SQL" />
            <TextInput label="Company" value={f.company} onChange={(e) => set('company')(e.target.value)} />
            <Select label="Job type" value={f.job_type} onChange={set('job_type')} options={[{ value: '', label: 'Any' }, { value: 'full_time', label: 'Full time' }, { value: 'internship', label: 'Internship' }, { value: 'part_time', label: 'Part time' }, { value: 'contract', label: 'Contract' }]} />
            <Select label="Work mode" value={f.work_mode} onChange={set('work_mode')} options={[{ value: '', label: 'Any' }, { value: 'remote', label: 'Remote' }, { value: 'hybrid', label: 'Hybrid' }]} />
            <Select label="Experience" value={f.experience} onChange={set('experience')} options={[{ value: '', label: 'Any' }, { value: 'fresher', label: 'Fresher / entry level' }, { value: 'experienced', label: 'Experienced' }]} />
            <Select label="Date posted" value={f.posted_within} onChange={set('posted_within')} options={[{ value: '', label: 'Any time' }, { value: '1', label: 'Last 24 hours' }, { value: '7', label: 'Last 7 days' }, { value: '30', label: 'Last 30 days' }]} />
            <Select label="Source" value={f.source} onChange={set('source')} options={[{ value: '', label: 'All sources' }, { value: 'adzuna', label: 'Adzuna' }, { value: 'remotive', label: 'Remotive' }, { value: 'arbeitnow', label: 'Arbeitnow' }]} />
            <label className="flex items-start gap-2 text-sm sm:col-span-2 lg:col-span-4">
              <input type="checkbox" checked={f.exclude_expired === 'true'} onChange={(e) => set('exclude_expired')(e.target.checked ? 'true' : '')} className="mt-0.5" />
              <span><span className="font-medium">Hide possibly expired jobs</span><span className="block text-xs text-muted">Jobs with unknown posting dates remain visible.</span></span>
            </label>
            <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-4">
              <Button type="submit" variant="primary" busy={loading}><Search className="h-4 w-4" aria-hidden />Search jobs</Button>
              <Button type="button" onClick={() => { setF(EMPTY); setResult(null) }}>Clear</Button>
            </div>
          </form>
        </Card>
      )}

      {toast && <div role="status" className="mb-4 rounded-lg bg-accent-soft px-4 py-2.5 text-sm text-accent">{toast}</div>}

      {tab === 'search' && result && (
        <div className="mb-4 space-y-2 text-sm">
          <div className="flex flex-wrap gap-2">
            {result.sources.map((s) => (
              <Badge key={s.source} tone={s.ok ? 'ok' : 'warn'}>
                {s.source}: {s.ok ? `${s.count} found` : s.count > 0 ? `Partial results · ${s.count} found · ${s.error}` : s.error}
              </Badge>
            ))}
          </div>
          <p className="text-muted">{result.sources.filter((s) => s.attribution).map((s) => s.attribution).join(' · ')}</p>
          {result.sources.some((s) => s.source === 'arbeitnow' && s.ok) && <p className="text-muted">Note: Arbeitnow mainly lists jobs in Germany and Europe. Remotive lists remote jobs. Add free Adzuna keys to include India-wide listings.</p>}
        </div>
      )}

      {error && <ErrorNote message={error} onRetry={() => void run(f)} />}
      {loading && <Spinner text="Searching job sources…" />}

      {!loading && !error && tab === 'search' && !result && (
        <EmptyState title="Search for opportunities" text="Enter a job title, skill or location above. Results come from the job sources that are available right now." />
      )}
      {!loading && tab === 'search' && result && list.length === 0 && (
        <EmptyState title="No jobs found" text="Try fewer filters, a broader keyword, or another location. Some sources may also be temporarily unavailable (see the status chips above)." />
      )}
      {tab === 'saved' && saved.length === 0 && <EmptyState title="No saved jobs yet" text="Save a job from the search results and it will appear here and in your tracker." />}

      {tab === 'search' && result && result.pages > 1 && (
        <nav aria-label="Pagination" className="mb-4 flex items-center gap-3 text-sm">
          <Button disabled={loading || result.page <= 1} onClick={() => void run(f, result.page - 1)}>Previous</Button>
          <span>Page {result.page} of {result.pages} · {result.total} jobs</span>
          <Button disabled={loading || result.page >= result.pages} onClick={() => void run(f, result.page + 1)}>Next</Button>
        </nav>
      )}
      <div className="space-y-3">
        {list.map((j) => (
          <JobCard key={`${j.source}-${j.dedupe_key}-${j.url}`} job={j} saved={savedByKey.get(j.dedupe_key)} onSave={(x) => void toggleSave(x)} onApplied={(x) => void applied(x)} />
        ))}
      </div>
    </div>
  )
}
