// Drives the running app through a career start, a match and the main screens, saving
// screenshots. Usage: node e2e/smoke.mjs <base url> <screenshot dir>
import { chromium } from 'playwright'
import { toMatchDay } from './flow.mjs'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
// A fresh server has no career yet: its start page asking for one gets a 409, as intended.
const expected = (m) => m.text().includes('409') && m.location().url.endsWith('/api/career')
page.on('console', (m) => m.type() === 'error' && !expected(m) && errors.push(m.text()))

const shot = async (name) => page.screenshot({ path: `${out}/${name}.png`, fullPage: true })

// /start shows the start page even when the server still has a career open (from an
// earlier script, say), where / would show that career's dashboard.
await page.goto(new URL('/start', base).href)
await page.getByText('New career').waitFor()
await page.getByPlaceholder('Your name').fill('Alex')
// The club is picked from a dropdown: type to find it, then pick it.
await page.getByPlaceholder(/^Find a club/).fill('Arsenal')
await page.getByRole('option', { name: /^Arsenal/ }).first().click()
await shot('01-start')
await page.getByRole('button', { name: /^Start with/ }).click()
// Setting up a career takes several seconds (longer on a busy machine): the page shows its
// progress meanwhile.
await page.getByRole('progressbar', { name: 'Career setup progress' }).waitFor({ timeout: 10000 })
await page.getByText(/ \(\d of \d\)$/).waitFor({ timeout: 10000 })
await shot('01b-starting')
await page.getByText('Next match', { exact: true }).first().waitFor({ timeout: 90000 })
await shot('02-dashboard')
await toMatchDay(page)
await shot('03-matchday')
await page.getByRole('button', { name: 'Instant result' }).click()
await page.getByText('Statistics').waitFor({ timeout: 60000 })
await shot('04-report')
// The menu's entries, and the tabs above the page of an entry that holds several.
const open = async (entry, tab) => {
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: entry, exact: true }).click()
  if (tab) await page.getByRole('navigation', { name: entry }).getByRole('link', { name: tab, exact: true }).click()
}
for (const [entry, tab, name] of [['Squad', null, '05-squad'], ['Tactics', null, '06-tactics'], ['Competitions', 'League', '07-league'], ['Schedule', 'Fixtures', '08-fixtures'], ['Competitions', 'Cups', '08b-cups']]) {
  await open(entry, tab)
  await page.waitForTimeout(1200)
  await shot(name)
}
await open('Squad')
await page.waitForTimeout(800)
await page.locator('tbody tr').first().click()
await page.getByText('Best roles').waitFor()
await shot('09-player')

// Another club: League -> club page -> one of their players.
await open('Competitions', 'League')
await page.getByRole('link', { name: 'Chelsea', exact: true }).click()
await page.getByText('Budget', { exact: true }).waitFor()
await page.getByRole('heading', { name: 'Squad' }).waitFor()
await shot('10-club')
// The squad's rows, once loaded: until then the page's last row is the history's.
await page.locator('table').last().locator('tbody tr').nth(10).click()
await page.getByText('Best roles').waitFor()
await shot('11-club-player')

// Sim to date: a week on, the user's matches on the way played instantly, then a summary.
const header = page.locator('.mantine-AppShell-header')
const before = await header.innerText()
await page.getByRole('button', { name: 'Sim to…' }).click()
await page.getByRole('menuitem', { name: 'One week' }).click()
// Attached, not visible: at 0% the bar has no width, and a cold server's first step can take a while.
await page.getByRole('progressbar', { name: 'Simulation progress' }).waitFor({ state: 'attached', timeout: 10000 })
await shot('12-sim-progress')
const finished = page.getByRole('dialog', { name: 'Simulation finished' })
await finished.waitFor({ timeout: 180000 })
await shot('13-sim-summary')
const summary = await finished.innerText()
console.log(`sim summary: ${summary.replace(/\n+/g, ' | ')}`)
// Results first; any news (cup draws, say, or at the season's end a season summary) opens in
// its own window once the results window has closed.
const next = finished.getByRole('button', { name: /^(OK|News|Season summary)$/ })
const label = await next.innerText()
await next.click()
if (label !== 'OK') {
  const news = page.getByRole('dialog', { name: /^(News|Season summary)$/ })
  await news.waitFor({ timeout: 5000 })
  await shot('14-sim-news')
  console.log(`sim news: ${(await news.innerText()).replace(/\n+/g, ' | ').slice(0, 300)}`)
  await news.getByRole('button', { name: 'OK' }).click()
  await news.waitFor({ state: 'hidden', timeout: 5000 })
}
await page.waitForTimeout(500)
const after = await header.innerText()
if (after === before) errors.push('the date in the header did not move on after the sim')
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
