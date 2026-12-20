import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Badge, Button, Card, EmptyState, ErrorNote, PageHeader, Select, Spinner, TextArea, TextInput } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import { label } from '../lib/format.ts'
import { STATUSES } from '../types.ts'
import type { Application, ApplicationDetail, Status } from '../types.ts'

const tone = (s: Status) => (s === 'offer' ? 'ok' : s === 'rejected' ? 'danger' : s === 'saved' || s === 'interested' || s === 'withdrawn' ? 'neutral' : 'accent')
const blank = { company: '', job_title: '', job_url: '', status: 'saved' as Status, applied_on: '', interview_date: '', reminder_date: '', notes: '' }
type Form = typeof blank

export default function Tracker() {
  const [items, setItems] = useState<Application[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState('')
  const [editing, setEditing] = useState<number | 'new' | null>(null)
  const [form, setForm] = useState<Form>(blank)
  const [formErr, setFormErr] = useState<string | null>(null)
  const [detail, setDetail] = useState<ApplicationDetail | null>(null)
  const [detailErr, setDetailErr] = useState<string | null>(null)
  const [detailBusy, setDetailBusy] = useState(false)
  const [detailId, setDetailId] = useState<number | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try { setItems(await api.applications()) } catch (e) { setError(e instanceof Error ? e.message : 'Could not load applications.') }
  }, [])
  useEffect(() => { void load() }, [load])

  async function loadHistory(a: Application) {
    setDetailId(a.id)
    setDetailErr(null)
    setDetailBusy(true)
    try {
      setDetail(await api.application(a.id))
    } catch (e) {
      setDetail(null)
      setDetailErr(e instanceof Error ? e.message : 'Could not load application history.')
    } finally {
      setDetailBusy(false)
    }
  }

  function startEdit(a: Application | null) {
    setFormErr(null)
    setEditing(a ? a.id : 'new')
    setForm(a ? { company: a.company, job_title: a.job_title, job_url: a.job_url ?? '', status: a.status, applied_on: a.applied_on ?? '', interview_date: a.interview_date ?? '', reminder_date: a.reminder_date ?? '', notes: a.notes ?? '' } : blank)
  }

  async function save() {
    if (!form.company.trim() || !form.job_title.trim()) { setFormErr('Company and job title are required.'); return }
    const payload = { company: form.company.trim(), job_title: form.job_title.trim(), job_url: form.job_url.trim() || null, status: form.status,
      applied_on: form.applied_on || null, interview_date: form.interview_date || null, reminder_date: form.reminder_date || null, notes: form.notes || null }
    try {
      if (editing === 'new') await api.createApplication(payload)
      else if (typeof editing === 'number') await api.updateApplication(editing, payload)
      setEditing(null)
      await load()
    } catch (e) { setFormErr(e instanceof Error ? e.message : 'Could not save.') }
  }
  async function quickStatus(a: Application, status: Status) {
    try { await api.updateApplication(a.id, { status }); await load() } catch (e) { setError(e instanceof Error ? e.message : 'Could not update.') }
  }
  async function remove(a: Application) {
    if (!window.confirm(`Delete “${a.job_title}” at ${a.company}? This cannot be undone.`)) return
    try { await api.deleteApplication(a.id); await load() } catch (e) { setError(e instanceof Error ? e.message : 'Could not delete.') }
  }

  const shown = (items ?? []).filter((a) => !filter || a.status === filter)
  const counts = STATUSES.map((s) => ({ s, n: (items ?? []).filter((a) => a.status === s).length }))

  return (
    <div>
      <PageHeader title="Application Tracker" subtitle="Keep every opportunity, status change and note in one place." actions={<Button variant="primary" onClick={() => startEdit(null)}><Plus className="h-4 w-4" aria-hidden />Add application</Button>} />
      {error && <ErrorNote message={error} onRetry={() => void load()} />}
      {items === null && !error && <Spinner />}

      {items && (
        <div className="mb-4 flex flex-wrap gap-2">
          <Button variant={filter === '' ? 'primary' : 'secondary'} onClick={() => setFilter('')}>All ({items.length})</Button>
          {counts.map(({ s, n }) => <Button key={s} variant={filter === s ? 'primary' : 'secondary'} onClick={() => setFilter(s)}>{label(s)} ({n})</Button>)}
        </div>
      )}

      {editing !== null && (
        <Card className="mb-5">
          <h2 className="mb-3 font-semibold">{editing === 'new' ? 'Add application' : 'Edit application'}</h2>
          {formErr && <div className="mb-3"><ErrorNote message={formErr} /></div>}
          <div className="grid gap-3 sm:grid-cols-2">
            <TextInput label="Company *" value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} maxLength={300} />
            <TextInput label="Job title *" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} maxLength={300} />
            <TextInput label="Job link" type="url" placeholder="https://…" value={form.job_url} onChange={(e) => setForm({ ...form, job_url: e.target.value })} />
            <Select label="Status" value={form.status} onChange={(v) => setForm({ ...form, status: v as Status })} options={STATUSES.map((s) => ({ value: s, label: label(s) }))} />
            <TextInput label="Application date" type="date" value={form.applied_on} onChange={(e) => setForm({ ...form, applied_on: e.target.value })} />
            <TextInput label="Interview date" type="date" value={form.interview_date} onChange={(e) => setForm({ ...form, interview_date: e.target.value })} />
            <TextInput label="Reminder date" type="date" value={form.reminder_date} onChange={(e) => setForm({ ...form, reminder_date: e.target.value })} />
            <div className="sm:col-span-2"><TextArea label="Notes" rows={3} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} maxLength={5000} /></div>
          </div>
          <div className="mt-4 flex gap-2"><Button variant="primary" onClick={() => void save()}>Save</Button><Button onClick={() => setEditing(null)}>Cancel</Button></div>
        </Card>
      )}

      {items && items.length === 0 && editing === null && (
        <EmptyState title="No applications yet" text="Save a job from Job Discovery, click “I applied” after you apply, or add one manually." action={<Button variant="primary" onClick={() => startEdit(null)}>Add your first application</Button>} />
      )}

      <div className="space-y-3">
        {shown.map((a) => (
          <Card key={a.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="font-semibold">{a.job_title}</h3>
                <p className="text-sm text-muted">{a.company}</p>
                <p className="mt-1 text-xs text-muted">
                  {a.applied_on && <>Applied {a.applied_on} · </>}{a.interview_date && <>Interview {a.interview_date} · </>}{a.reminder_date && <>Reminder {a.reminder_date} · </>}Updated {new Date(a.updated_at).toLocaleDateString()}
                </p>
              </div>
              <Badge tone={tone(a.status)}>{label(a.status)}</Badge>
            </div>
            {a.notes && <p className="mt-2 whitespace-pre-line text-sm">{a.notes}</p>}
            <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line pt-3">
              <label className="text-sm text-muted" htmlFor={`st-${a.id}`}>Status</label>
              <select id={`st-${a.id}`} value={a.status} onChange={(e) => void quickStatus(a, e.target.value as Status)} className="rounded-lg border border-line bg-surface px-2 py-1 text-sm">
                {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
              </select>
              {a.job_url && <a href={a.job_url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent underline">Open job</a>}
              <Button variant="ghost" busy={detailBusy && detailId === a.id} onClick={() => void loadHistory(a)}>History</Button>
              <Button variant="ghost" onClick={() => startEdit(a)}><Pencil className="h-4 w-4" aria-hidden />Edit</Button>
              <Button variant="ghost" onClick={() => void remove(a)}><Trash2 className="h-4 w-4" aria-hidden />Delete</Button>
            </div>
            {detail?.id === a.id && (
              <ul className="mt-3 space-y-1 rounded-lg bg-soft p-3 text-sm">
                {detail.history.map((h, i) => <li key={i}>{new Date(h.at).toLocaleString()} — {h.from_status ? `${label(h.from_status)} → ` : 'Created as '}{label(h.to_status)}</li>)}
              </ul>
            )}
            {detailErr && detailId === a.id && (
              <div className="mt-3"><ErrorNote message={detailErr} onRetry={() => void loadHistory(a)} /></div>
            )}
          </Card>
        ))}
      </div>
    </div>
  )
}
