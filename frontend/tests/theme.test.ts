import { beforeEach, describe, expect, it } from 'vitest'
import { readStoredTheme } from '../src/lib/theme.tsx'

describe('readStoredTheme', () => {
  beforeEach(() => localStorage.clear())
  it('returns the saved theme', () => { localStorage.setItem('jobpilot-theme', 'dark'); expect(readStoredTheme()).toBe('dark') })
  it('ignores invalid values', () => { localStorage.setItem('jobpilot-theme', 'purple'); expect(['light', 'dark']).toContain(readStoredTheme()) })
})
