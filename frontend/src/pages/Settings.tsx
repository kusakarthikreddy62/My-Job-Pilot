import { Download, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Button, Card, ErrorNote, Notice, PageHeader, TextInput } from '../components/ui.tsx'
import { downloadFile, api } from '../lib/api.ts'

export default function Settings() {
  const [confirm, setConfirm] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function exportData() {
    setErr(null); setMsg(null)
    try { await downloadFile('/api/me/export', 'my-job-pilot-data.json'); setMsg('Your data file was downloaded.') } catch (e) { setErr(e instanceof Error ? e.message : 'Export failed.') }
  }
  async function remove() {
    setBusy(true); setErr(null); setMsg(null)
    try {
      const r = await api.deleteMyData()
      const n = Object.values(r.deleted).reduce((a, b) => a + b, 0)
      setMsg(`Deleted ${n} stored records. Your sign-in account itself is separate and is not removed here.`)
      setConfirm('')
    } catch (e) { setErr(e instanceof Error ? e.message : 'Deletion failed.') } finally { setBusy(false) }
  }

  return (
    <div>
      <PageHeader title="Privacy & data" subtitle="You control what My Job Pilot stores about you." />
      <div className="max-w-2xl space-y-4">
        {msg && <Notice tone="accent">{msg}</Notice>}
        {err && <ErrorNote message={err} />}
        <Card className="space-y-2">
          <h2 className="font-semibold">What we store</h2>
          <p className="text-sm text-muted">Saved jobs, your application tracker, preferences, practice results and a small summary of each resume analysis (job title, score, date). Uploaded resumes and their text are processed in memory and are <strong>not</strong> stored.</p>
        </Card>
        <Card className="space-y-3">
          <h2 className="font-semibold">Download my data</h2>
          <p className="text-sm text-muted">A JSON file with everything stored about you.</p>
          <Button onClick={() => void exportData()}><Download className="h-4 w-4" aria-hidden />Download my data</Button>
        </Card>
        <Card className="space-y-3">
          <h2 className="font-semibold text-danger">Delete my data</h2>
          <p className="text-sm text-muted">Permanently removes your saved jobs, applications, history, preferences and practice results. This cannot be undone. Consider downloading your data first.</p>
          <TextInput label="Type DELETE to confirm" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="off" />
          <Button variant="danger" busy={busy} disabled={confirm !== 'DELETE'} onClick={() => void remove()}><Trash2 className="h-4 w-4" aria-hidden />Delete everything</Button>
        </Card>
      </div>
    </div>
  )
}
