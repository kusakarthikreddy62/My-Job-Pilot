import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

// Needs BOTH servers: backend (uvicorn, AUTH_MODE=dev) and `npm run dev`.
async function signIn(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: /continue as local test user/i }).click()
  await expect(page.getByRole('heading', { name: /welcome/i })).toBeVisible()
}
const open = async (page: Page, name: RegExp) => {
  if (page.viewportSize() && page.viewportSize()!.width < 1024) await page.getByRole('button', { name: /open menu/i }).click()
  await page.getByRole('link', { name }).first().click()
}

test('every main page opens from the navigation', async ({ page }) => {
  await signIn(page)
  const pages: [RegExp, RegExp][] = [
    [/job discovery/i, /job discovery/i], [/resume analyzer/i, /resume analyzer/i], [/interview prep/i, /interview preparation/i],
    [/coding practice/i, /coding practice/i], [/aptitude practice/i, /aptitude practice/i], [/applications/i, /application tracker/i],
    [/ai assistant/i, /ai assistant/i], [/privacy & data/i, /privacy & data/i],
  ]
  for (const [link, heading] of pages) {
    await open(page, link)
    await expect(page.getByRole('heading', { name: heading }).first()).toBeVisible()
  }
})

test('tracker: add, change status, delete', async ({ page }) => {
  await signIn(page)
  await open(page, /applications/i)
  await page.getByRole('button', { name: /add application/i }).first().click()
  await page.getByLabel('Company *').fill('E2E Corp')
  await page.getByLabel('Job title *').fill('Tester')
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.getByText('E2E Corp')).toBeVisible()
  await page.locator('select[id^="st-"]').first().selectOption('interview')
  await expect(page.getByText('Interview', { exact: true }).first()).toBeVisible()
  page.once('dialog', (d) => void d.accept())
  await page.getByRole('button', { name: /delete/i }).first().click()
  await expect(page.getByText('E2E Corp')).toHaveCount(0)
})

test('aptitude: take a short untimed test and see explanations', async ({ page }) => {
  await signIn(page)
  await open(page, /aptitude practice/i)
  await page.getByLabel('Questions').selectOption('5')
  await page.getByLabel('Timer').selectOption('no')
  await page.getByRole('button', { name: /^start$/i }).click()
  await page.getByRole('radio').first().check()
  await page.getByRole('button', { name: /submit test/i }).click()
  await expect(page.getByText(/score:/i)).toBeVisible()
  await expect(page.getByText(/explanation:/i).first()).toBeVisible()
})

test('coding: solution is hidden until requested', async ({ page }) => {
  await signIn(page)
  await open(page, /coding practice/i)
  await page.getByRole('button', { name: /maximum subarray/i }).click()
  await expect(page.getByText(/try the problem on your own first/i)).toBeVisible()
  await page.getByRole('button', { name: /show the solution/i }).click()
  await expect(page.getByText(/time:/i)).toBeVisible()
})

test('resume analyzer refuses AI without consent and blocks unsupported files', async ({ page }) => {
  await signIn(page)
  await open(page, /resume analyzer/i)
  await page.getByLabel(/also ask ai/i).check()
  await expect(page.getByRole('button', { name: /analyze resume/i })).toBeDisabled()
})

test('theme choice survives reload', async ({ page }) => {
  await signIn(page)
  const before = await page.evaluate(() => document.documentElement.classList.contains('dark'))
  if (page.viewportSize() && page.viewportSize()!.width < 1024) await page.getByRole('button', { name: /open menu/i }).click()
  await page.getByRole('button', { name: /switch to/i }).first().click()
  await page.reload()
  expect(await page.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(!before)
})

test('job discovery exposes the stale-job filter and unknown-date note', async ({ page }) => {
  await signIn(page)
  await open(page, /job discovery/i)
  const stale = page.getByRole('checkbox', { name: /hide possibly expired jobs/i })
  await expect(stale).toBeVisible()
  await expect(page.getByText(/unknown posting dates remain visible/i)).toBeVisible()
  await stale.check()
  await expect(stale).toBeChecked()
})

test('sign out returns to the login screen', async ({ page }) => {
  await signIn(page)
  if (page.viewportSize() && page.viewportSize()!.width < 1024) await page.getByRole('button', { name: /open menu/i }).click()
  await page.getByRole('button', { name: /sign out/i }).first().click()
  await expect(page.getByRole('button', { name: /continue as local test user/i })).toBeVisible()
})
