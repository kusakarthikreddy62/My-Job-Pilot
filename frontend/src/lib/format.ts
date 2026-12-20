export function timeAgo(iso: string | null | undefined, now: Date = new Date()): string | null {
  if (!iso) return null
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return null
  const days = Math.floor((now.getTime() - t) / 86_400_000)
  if (days < 0) return 'today'
  if (days === 0) return 'today'
  if (days === 1) return 'yesterday'
  if (days < 30) return `${days} days ago`
  if (days < 365) return `${Math.floor(days / 30)} mo ago`
  return `${Math.floor(days / 365)} yr ago`
}

export const label = (s: string | null | undefined) => (s ? s.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase()) : '')

/** Build the editable improved-resume draft by applying the suggestions the user accepted. */
export function applySuggestions(resume: string, accepted: { existing: string; suggested: string }[]): string {
  let out = resume
  for (const s of accepted) {
    if (s.existing && out.includes(s.existing)) out = out.replace(s.existing, s.suggested)
  }
  return out
}

export function percent(correct: number, total: number): number {
  return total > 0 ? Math.round((correct / total) * 100) : 0
}
