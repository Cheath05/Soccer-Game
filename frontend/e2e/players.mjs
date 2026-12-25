// Finding players, saving them for later and the sandbox, on a tablet, a phone and a computer, for a
// career in slot 1 (club or college; its page is Transfers or Players). Changes that career.
// Usage: node e2e/players.mjs <url> <dir>
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
await fetch(new URL('/api/saves/1/load?autosave=true', base), { method: 'POST' })
const career = await (await fetch(new URL('/api/career', base))).json()
const club = !career.college && !career.nation_only
const home = club ? '/transfers' : '/players'
const browser = await chromium.launch()
const errors = []
const check = (ok, what) => ok || errors.push(what)
for (const [name, viewport] of [['tablet', { width: 1194, height: 834 }], ['phone', { width: 390, height: 844 }], ['computer', { width: 1440, height: 900 }]]) {
  const touch = name !== 'computer'
  const context = await browser.newContext({ viewport, hasTouch: touch, isMobile: touch, deviceScaleFactor: touch ? 2 : 1 })
  const page = await context.newPage()
  page.setDefaultTimeout(10_000)
  page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`))
  page.on('console', (m) => m.type() === 'error' && errors.push(`${name}: ${m.text()}`))
  const look = async (what) => {
    await page.waitForTimeout(500)
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    check(wide <= 1, `${name} ${what}: the page is ${wide}px too wide`)
    await page.screenshot({ path: `${out}/players-${club ? 'club' : 'college'}-${name}-${what}.png` })
  }
  const rows = page.locator('tbody tr')
  const total = async () => Number((await page.getByText(/^(.* of )?[\d,]+ players?$/).textContent()).replace(/.* of |\D/g, ''))
  await page.goto(new URL(home, base).href)
  await page.getByText('Professionals', { exact: true }).click()
  await rows.first().waitFor()
  await page.waitForTimeout(400)
  const everyone = await total()
  await look('all')

  // Ready-made, then narrowed to a country found by its other name.
  await page.getByRole('button', { name: 'Best prospects' }).click()
  await page.getByRole('combobox', { name: 'Country' }).fill('holland')
  await page.getByRole('option', { name: /^Netherlands/ }).click()
  await page.getByText('ST', { exact: true }).first().click()
  await page.waitForTimeout(700)
  const few = await total()
  check(few > 0 && few < everyone / 50, `${name}: ${few} young Dutch strikers of ${everyone}`)
  await page.getByRole('button', { name: /^More filters/ }).click()
  await look('narrowed')

  // Another order from the list; saved for later; still there when he comes back.
  await page.getByRole('button', { name: /^Fewer filters/ }).click()
  await page.getByRole('combobox', { name: 'Sort by' }).click()
  await page.getByRole('option', { name: 'Name', exact: true }).click()
  await page.waitForTimeout(500)
  const save = rows.first().getByRole('button', { name: /^Save .* for later$/ })
  if (await save.count()) await save.click() // not saved by a run before
  await rows.first().getByRole('button', { name: /off your saved players$/ }).waitFor()
  await rows.first().getByRole('link').first().click()
  await page.getByRole('button', { name: 'Saved', exact: true }).waitFor()
  await look('player')
  await page.goBack()
  await page.waitForTimeout(700)
  check((await total()) === few, `${name}: the search is not as it was left`)
  await page.getByRole('tab', { name: 'Saved players' }).click()
  await rows.first().waitFor()
  await look('saved')
  await rows.first().getByRole('button', { name: /off your saved players$/ }).click()
  await page.getByText(/^Nobody yet/).waitFor()

  // The sandbox: money, and any coach.
  await page.goto(new URL('/settings', base).href)
  await page.getByText('Sandbox', { exact: true }).scrollIntoViewIfNeeded()
  const own = page.getByLabel('Your own savings now')
  const before = await own.textContent()
  await page.getByRole('button', { name: /\+ .10M/ }).last().click()
  await page.waitForFunction((b) => document.querySelector('[aria-label="Your own savings now"]').textContent !== b, before)
  await look('sandbox')
  await page.goto(new URL('/manager?tab=coaches', base).href)
  await page.getByText('Looking for work').waitFor()
  await page.getByRole('button', { name: /sandbox/ }).scrollIntoViewIfNeeded().catch(() => undefined)
  await look('coaches')
  await context.close()
}
await browser.close()
console.log(errors.length ? errors.join('\n') : 'no browser errors')
process.exit(errors.length ? 1 : 0)
