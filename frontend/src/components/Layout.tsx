import { Briefcase, Calculator, ClipboardList, Code2, FileText, GraduationCap, LayoutDashboard, LogOut, Menu, Moon, Settings, Sparkles, Sun, X } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../lib/auth.tsx'
import { useTheme } from '../lib/theme.tsx'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/jobs', label: 'Job Discovery', icon: Briefcase },
  { to: '/resume', label: 'Resume Analyzer', icon: FileText },
  { to: '/interview', label: 'Interview Prep', icon: GraduationCap },
  { to: '/coding', label: 'Coding Practice', icon: Code2 },
  { to: '/aptitude', label: 'Aptitude Practice', icon: Calculator },
  { to: '/tracker', label: 'Applications', icon: ClipboardList },
  { to: '/assistant', label: 'AI Assistant', icon: Sparkles },
  { to: '/settings', label: 'Privacy & data', icon: Settings },
]

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? 'bg-accent-soft text-accent' : 'text-muted hover:bg-soft hover:text-fg'}`
          }
        >
          <Icon className="h-4 w-4" aria-hidden /> {label}
        </NavLink>
      ))}
    </nav>
  )
}

export default function Layout() {
  const { user, signOut, mode } = useAuth()
  const { theme, toggle } = useTheme()
  const [open, setOpen] = useState(false)

  const footer = (
    <div className="mt-auto space-y-2 border-t border-line pt-4">
      <button onClick={toggle} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted hover:bg-soft hover:text-fg" aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>
        {theme === 'dark' ? <Sun className="h-4 w-4" aria-hidden /> : <Moon className="h-4 w-4" aria-hidden />}
        {theme === 'dark' ? 'Light mode' : 'Dark mode'}
      </button>
      <div className="px-3 text-xs text-muted">
        <p className="truncate font-medium text-fg">{user?.name}</p>
        {user?.email && <p className="truncate">{user.email}</p>}
        {mode === 'dev' && <p className="mt-1 text-warn">Local dev mode</p>}
      </div>
      <button onClick={() => void signOut()} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted hover:bg-soft hover:text-fg">
        <LogOut className="h-4 w-4" aria-hidden /> Sign out
      </button>
    </div>
  )

  return (
    <div className="min-h-full lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:p-2">Skip to content</a>

      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-surface p-4 lg:flex lg:h-screen lg:sticky lg:top-0">
        <div className="mb-6 flex items-center gap-2 px-3 text-lg font-semibold tracking-tight">
          <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-on-accent"><Briefcase className="h-4 w-4" aria-hidden /></span> My Job Pilot
        </div>
        <Nav />
        {footer}
      </aside>

      {/* Mobile top bar + drawer */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-surface px-4 py-3 lg:hidden">
        <span className="font-semibold">My Job Pilot</span>
        <button onClick={() => setOpen(true)} aria-label="Open menu" className="rounded-lg p-2 hover:bg-soft"><Menu className="h-5 w-5" /></button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button className="absolute inset-0 bg-black/40" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-0 flex h-full w-72 max-w-[85vw] flex-col bg-surface p-4 shadow-xl">
            <button onClick={() => setOpen(false)} aria-label="Close menu" className="mb-3 self-end rounded-lg p-2 hover:bg-soft"><X className="h-5 w-5" /></button>
            <Nav onNavigate={() => setOpen(false)} />
            {footer}
          </div>
        </div>
      )}

      <main id="main" className="min-w-0 flex-1 px-4 py-6 sm:px-8 lg:py-10">
        <div className="mx-auto max-w-6xl"><Outlet /></div>
      </main>
    </div>
  )
}
