import { describe, expect, it } from 'vitest'
import { errorMessage } from '../src/lib/api.ts'
import { applySuggestions, label, percent, timeAgo } from '../src/lib/format.ts'

describe('errorMessage', () => {
  it('uses string detail', () => expect(errorMessage({ detail: 'Nope' }, 422)).toBe('Nope'))
  it('summarises validation errors', () => expect(errorMessage({ detail: [{ loc: ['body', 'company'], msg: 'field required' }] }, 422)).toContain('company'))
  it('falls back by status', () => {
    expect(errorMessage(null, 401)).toMatch(/sign in/i)
    expect(errorMessage(null, 500)).toMatch(/our side/i)
  })
})
describe('format helpers', () => {
  it('timeAgo', () => {
    const now = new Date('2026-12-19T00:00:00Z')
    expect(timeAgo('2026-12-19T00:00:00Z', now)).toBe('today')
    expect(timeAgo('2026-12-17T00:00:00Z', now)).toBe('2 days ago')
    expect(timeAgo(null, now)).toBeNull()
    expect(timeAgo('garbage', now)).toBeNull()
  })
  it('label', () => expect(label('full_time')).toBe('Full time'))
  it('percent handles zero', () => { expect(percent(0, 0)).toBe(0); expect(percent(1, 4)).toBe(25) })
  it('applySuggestions only replaces text that exists', () => {
    expect(applySuggestions('Built an app', [{ existing: 'Built an app', suggested: 'Developed an app' }])).toBe('Developed an app')
    expect(applySuggestions('Built an app', [{ existing: 'Led a team', suggested: 'x' }])).toBe('Built an app')
  })
})
