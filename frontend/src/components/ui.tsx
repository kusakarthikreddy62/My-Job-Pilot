import { Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'
export function Button({ variant = 'secondary', busy, className, children, disabled, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; busy?: boolean }) {
  const styles: Record<Variant, string> = {
    primary: 'bg-accent text-on-accent hover:opacity-90',
    secondary: 'bg-surface border border-line text-fg hover:bg-soft',
    ghost: 'text-muted hover:text-fg hover:bg-soft',
    danger: 'bg-danger-soft text-danger border border-line hover:opacity-90',
  }
  return (
    <button
      {...rest}
      disabled={disabled || busy}
      className={cx('inline-flex min-h-9 items-center justify-center gap-2 rounded-lg px-3.5 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50', styles[variant], className)}
    >
      {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  )
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx('rounded-xl border border-line bg-surface p-4 sm:p-5', className)}>{children}</div>
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-muted">{subtitle}</p>}
      </div>
      {actions}
    </div>
  )
}

type Tone = 'neutral' | 'accent' | 'ok' | 'warn' | 'danger'
export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: Tone }) {
  const t: Record<Tone, string> = {
    neutral: 'bg-soft text-muted', accent: 'bg-accent-soft text-accent', ok: 'bg-ok-soft text-ok', warn: 'bg-warn-soft text-warn', danger: 'bg-danger-soft text-danger',
  }
  return <span className={cx('inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium', t[tone])}>{children}</span>
}

export function Spinner({ text = 'Loading…' }: { text?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-8 text-sm text-muted">
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> {text}
    </div>
  )
}

export function EmptyState({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line px-6 py-10 text-center">
      <p className="font-medium">{title}</p>
      <p className="mx-auto mt-1 max-w-md text-sm text-muted">{text}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-danger-soft px-4 py-3 text-sm text-danger">
      <span>{message}</span>
      {onRetry && <Button variant="secondary" onClick={onRetry}>Try again</Button>}
    </div>
  )
}

export function Notice({ children, tone = 'warn' }: { children: ReactNode; tone?: 'warn' | 'accent' }) {
  return <div className={cx('rounded-lg px-4 py-3 text-sm', tone === 'warn' ? 'bg-warn-soft text-warn' : 'bg-accent-soft text-accent')}>{children}</div>
}

const field = 'w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm placeholder:text-muted focus:border-accent'
export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  const { label, id, ...rest } = props
  const fid = id ?? `f-${label.replace(/\W+/g, '-').toLowerCase()}`
  return (
    <label htmlFor={fid} className="block text-sm">
      <span className="mb-1 block font-medium">{label}</span>
      <input id={fid} {...rest} className={cx(field, rest.className)} />
    </label>
  )
}
export function TextArea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string }) {
  const { label, id, ...rest } = props
  const fid = id ?? `f-${label.replace(/\W+/g, '-').toLowerCase()}`
  return (
    <label htmlFor={fid} className="block text-sm">
      <span className="mb-1 block font-medium">{label}</span>
      <textarea id={fid} {...rest} className={cx(field, rest.className)} />
    </label>
  )
}
export function Select({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[] }) {
  const fid = `s-${label.replace(/\W+/g, '-').toLowerCase()}`
  return (
    <label htmlFor={fid} className="block text-sm">
      <span className="mb-1 block font-medium">{label}</span>
      <select id={fid} value={value} onChange={(e) => onChange(e.target.value)} className={field}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  )
}

export function diffTone(d: string): Tone {
  return d === 'Easy' ? 'ok' : d === 'Hard' ? 'danger' : 'warn'
}
