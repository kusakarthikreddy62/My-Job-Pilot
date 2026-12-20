import { ArrowRight } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Button, Card, EmptyState, ErrorNote, PageHeader, Select, Spinner, TextInput } from '../components/ui.tsx'
import { useAuth } from '../lib/auth.tsx'
import { api } from '../lib/api.ts'
import { label, percent, timeAgo } from '../lib/format.ts'
import { STATUSES } from '../types.ts'
import type { Dashboard as Data, Job, Preferences } from '../types.ts'

const NO_PREFS: Preferences = { keywords: '', location: '', experience: '', job_type: '', work_mode: '' }

function Stat({ title, children, to, cta }: { title: string; children: React.ReactNode; to: string; cta: string }) {
  return (
    <Card className="flex flex-col gap-2">
      <h2 className="text-sm font-medium text-muted">{title}</h2>
      <div className="flex-1">{children}</div>
      <Link to={to} className="inline-flex items-center gap-1 text-sm text-accent hover:underline">{cta}<ArrowRight className="h-3.5 w-3.5" aria-hidden /></Link>
    </Card>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const [d, setD] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [prefs, setPrefs] = useState<Preferences>(NO_PREFS)
  const [hasPrefs, setHasPrefs] = useState(false)
  const [recs, setRecs] = useState<Job[] | null>(null)
  const [recErr, setRecErr] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [prefsErr, setPrefsErr] = useState<string | null>(null)

  const loadRecs = useCallback((p: Preferences) => {
    setRecErr(null); setRecs(null)
    api.searchJobs({ q: p.keywords, location: p.location, experience: p.experience, job_type: p.job_type, work_mode: p.work_mode })
      .then((r) => setRecs(r.jobs.slice(0, 5))).catch((e: unknown) => setRecErr(e instanceof Error ? e.message : 'Could not load recommendations.'))
  }, [])

  const loadPrefs = useCallback(() => {
    setPrefsErr(null)
    api.getPrefs().then((p) => {
      setPrefs(p)
      if (p.keywords || p.location) {
        setHasPrefs(true)
        loadRecs(p)
      }
    }).catch((e: unknown) => setPrefsErr(e instanceof Error ? e.message : 'Could not load your preferences.'))
  }, [loadRecs])

  useEffect(() => {
    api.dashboard().then(setD).catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load your dashboard.'))
    loadPrefs()
  }, [loadPrefs])

  async function savePrefs() {
    setSaving(true)
    try { const p = await api.savePrefs(prefs); setHasPrefs(true); loadRecs(p) } catch (e) { setRecErr(e instanceof Error ? e.message : 'Could not save.') } finally { setSaving(false) }
  }

  if (error) return <ErrorNote message={error} onRetry={() => window.location.reload()} />
  if (!d) return <Spinner />

  return (
    <div>
      <PageHeader title={`Welcome, ${user?.name.split(' ')[0] ?? 'there'}`} subtitle="Everything here comes from your own activity. Nothing is pre-filled or made up." />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <Stat title="Applications" to="/tracker" cta="Open tracker">
          {d.applications.total === 0 ? <p className="text-sm text-muted">No applications yet. Save a job or add one to start tracking.</p> : (
            <div><p className="text-3xl font-semibold">{d.applications.total}</p><div className="mt-2 flex flex-wrap gap-1.5">{STATUSES.filter((s) => d.applications.by_status[s]).map((s) => <Badge key={s}>{label(s)}: {d.applications.by_status[s]}</Badge>)}</div></div>
          )}
        </Stat>
        <Stat title="Saved jobs" to="/jobs" cta="Find jobs">
          {d.saved_jobs.total === 0 ? <p className="text-sm text-muted">Nothing saved yet.</p> : <ul className="space-y-1 text-sm">{d.saved_jobs.recent.map((j) => <li key={j.id} className="truncate"><a className="hover:underline" href={j.url} target="_blank" rel="noopener noreferrer">{j.title}</a> <span className="text-muted">· {j.company}</span></li>)}</ul>}
        </Stat>
        <Stat title="Latest resume analysis" to="/resume" cta="Analyze a resume">
          {d.resume ? <div><p className="text-3xl font-semibold">{d.resume.last_score}<span className="text-base font-normal text-muted">/100 est.</span></p><p className="text-sm text-muted">{d.resume.last_job ?? 'Pasted job'} · {timeAgo(d.resume.at)}</p></div> : <p className="text-sm text-muted">You haven’t analyzed a resume yet.</p>}
        </Stat>
        <Stat title="Interview preparation" to="/interview" cta="Practice">
          <p className="text-sm">{d.interview.reviewed === 0 ? <span className="text-muted">No questions reviewed yet.</span> : <><span className="text-3xl font-semibold">{d.interview.reviewed}</span> questions reviewed</>}</p>
        </Stat>
        <Stat title="Coding practice" to="/coding" cta="Solve a problem">
          <p className="text-sm">{d.coding.solved === 0 ? <span className="text-muted">No problems solved yet.</span> : <><span className="text-3xl font-semibold">{d.coding.solved}</span> solved</>}</p>
        </Stat>
        <Stat title="Aptitude practice" to="/aptitude" cta="Take a test">
          <p className="text-sm">{d.aptitude.attempted === 0 ? <span className="text-muted">No questions answered yet.</span> : <><span className="text-3xl font-semibold">{percent(d.aptitude.correct, d.aptitude.attempted)}%</span> accuracy over {d.aptitude.attempted} questions</>}</p>
        </Stat>
      </div>

      {d.next_actions.length > 0 && (
        <Card className="mt-4">
          <h2 className="mb-2 text-sm font-medium text-muted">Recommended next steps</h2>
          <ul className="space-y-1.5 text-sm">{d.next_actions.map((a) => <li key={a.text}><Link to={a.to} className="text-accent hover:underline">{a.text}</Link></li>)}</ul>
        </Card>
      )}
      {d.upcoming.length > 0 && (
        <Card className="mt-4">
          <h2 className="mb-2 text-sm font-medium text-muted">Upcoming reminders and interviews</h2>
          <ul className="space-y-1 text-sm">{d.upcoming.map((u) => (
            <li key={u.id}>{u.interview_date ? `Interview ${u.interview_date}` : `Reminder ${u.reminder_date}`} — {u.job_title} at {u.company}</li>
          ))}</ul>
        </Card>
      )}
      {d.resume_history.length > 1 && (
        <Card className="mt-4">
          <h2 className="mb-2 text-sm font-medium text-muted">Resume analysis history (estimated alignment)</h2>
          <ul className="space-y-1 text-sm">{d.resume_history.map((r, i) => (
            <li key={i} className="flex justify-between"><span>{r.job ?? 'Pasted job'} · {timeAgo(r.at)}</span><span className="font-medium">{r.score}/100</span></li>
          ))}</ul>
        </Card>
      )}

      <Card className="mt-4">
        <h2 className="mb-2 text-sm font-medium text-muted">Recent activity</h2>
        {d.recent_activity.length === 0 ? <p className="text-sm text-muted">Nothing yet. Your actions will appear here.</p> : (
          <ul className="space-y-1 text-sm">{d.recent_activity.map((a, i) => <li key={i} className="flex justify-between gap-3"><span>{a.text}</span><span className="shrink-0 text-muted">{timeAgo(a.at)}</span></li>)}</ul>
        )}
      </Card>

      <h2 className="mb-3 mt-8 text-lg font-semibold">Jobs picked from your preferences</h2>
      {prefsErr && <div className="mb-4"><ErrorNote message={prefsErr} onRetry={loadPrefs} /></div>}
      {!hasPrefs ? (
        <Card className="space-y-3">
          <p className="text-sm text-muted">Tell us what you’re looking for and we’ll search the job sources for you. You can change this any time.</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <TextInput label="Role or skill" value={prefs.keywords} onChange={(e) => setPrefs({ ...prefs, keywords: e.target.value })} placeholder="e.g. data analyst" />
            <TextInput label="Location" value={prefs.location} onChange={(e) => setPrefs({ ...prefs, location: e.target.value })} />
            <Select label="Experience" value={prefs.experience} onChange={(v) => setPrefs({ ...prefs, experience: v as Preferences['experience'] })} options={[{ value: '', label: 'Any' }, { value: 'fresher', label: 'Fresher' }, { value: 'experienced', label: 'Experienced' }]} />
            <Select label="Job type" value={prefs.job_type} onChange={(v) => setPrefs({ ...prefs, job_type: v as Preferences['job_type'] })} options={[{ value: '', label: 'Any' }, { value: 'full_time', label: 'Full time' }, { value: 'internship', label: 'Internship' }]} />
            <Select label="Work mode" value={prefs.work_mode} onChange={(v) => setPrefs({ ...prefs, work_mode: v as Preferences['work_mode'] })} options={[{ value: '', label: 'Any' }, { value: 'remote', label: 'Remote' }, { value: 'hybrid', label: 'Hybrid' }]} />
          </div>
          <Button variant="primary" busy={saving} disabled={!prefs.keywords.trim() && !prefs.location.trim()} onClick={() => void savePrefs()}>Save and find jobs</Button>
        </Card>
      ) : (
        <>
          {recErr && <ErrorNote message={recErr} />}
          {!recs && !recErr && <Spinner text="Searching…" />}
          {recs && recs.length === 0 && <EmptyState title="No matching jobs right now" text="Try broader preferences in Job Discovery." action={<Link to="/jobs" className="text-accent underline">Open Job Discovery</Link>} />}
          <div className="space-y-2">{recs?.map((j) => (
            <Card key={j.id ?? j.url} className="flex flex-wrap items-center justify-between gap-2">
              <div><p className="font-medium">{j.title}</p><p className="text-sm text-muted">{j.company}{j.location ? ` · ${j.location}` : ''} · via {j.source}</p></div>
              <a href={j.url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent underline">View original posting</a>
            </Card>
          ))}</div>
          <button className="mt-2 text-sm text-muted underline" onClick={() => setHasPrefs(false)}>Change preferences</button>
        </>
      )}
    </div>
  )
}
