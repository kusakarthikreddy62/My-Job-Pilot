import { Send } from 'lucide-react'
import { useRef, useState } from 'react'
import { Button, Card, ErrorNote, Notice, PageHeader, TextArea } from '../components/ui.tsx'
import { api } from '../lib/api.ts'
import type { ChatTurn } from '../types.ts'

const IDEAS = ['Explain the difference between a process and a thread in simple words.', 'How should I prepare for a TCS or Infosys interview in 4 weeks?', 'What is the STAR method? Give an example.', 'How do I explain a gap in my career honestly?']

export default function Assistant() {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [msg, setMsg] = useState('')
  const [ctx, setCtx] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  async function send(text: string) {
    const m = text.trim()
    if (!m || busy) return
    setBusy(true); setError(null); setMsg('')
    const history = turns
    setTurns([...history, { role: 'user', content: m }])
    try {
      const r = await api.chat(m, history.slice(-8), ctx.trim() || undefined)
      setTurns((t) => [...t, { role: 'assistant', content: r.reply }])
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The assistant could not answer.')
      setMsg(m)
      setTurns(history)
    } finally { setBusy(false); window.setTimeout(() => end.current?.scrollIntoView({ behavior: 'smooth' }), 50) }
  }

  return (
    <div>
      <PageHeader title="AI Assistant" subtitle="Ask about careers, coding, aptitude, interviews or resumes. It explains simply and tells you when it is unsure." />
      <Notice tone="accent">The assistant cannot browse the internet and can make mistakes. Verify salaries, openings and company details from official sources.</Notice>
      <div className="mt-4 space-y-3">
        {turns.length === 0 && <Card><p className="mb-2 text-sm font-medium">Try asking</p><div className="flex flex-wrap gap-2">{IDEAS.map((i) => <Button key={i} onClick={() => void send(i)}>{i}</Button>)}</div></Card>}
        {turns.map((t, i) => (
          <div key={i} className={`max-w-3xl whitespace-pre-wrap rounded-xl px-4 py-3 text-sm ${t.role === 'user' ? 'ml-auto bg-accent text-on-accent' : 'border border-line bg-surface'}`}>{t.content}</div>
        ))}
        {busy && <p role="status" className="text-sm text-muted">Thinking…</p>}
        {error && <ErrorNote message={error} />}
        <div ref={end} />
      </div>
      <Card className="mt-4 space-y-3">
        <details><summary className="cursor-pointer text-sm text-muted">Add context (optional): a job description, a question or part of your resume</summary><div className="mt-2"><TextArea label="Context" rows={4} value={ctx} onChange={(e) => setCtx(e.target.value)} maxLength={6000} /></div></details>
        <TextArea label="Your question" rows={3} value={msg} maxLength={4000} onChange={(e) => setMsg(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) void send(msg) }} />
        <div className="flex items-center justify-between"><span className="text-xs text-muted">Ctrl+Enter to send</span><Button variant="primary" busy={busy} disabled={!msg.trim()} onClick={() => void send(msg)}><Send className="h-4 w-4" aria-hidden />Send</Button></div>
      </Card>
    </div>
  )
}
