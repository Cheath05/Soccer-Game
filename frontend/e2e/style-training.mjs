// Training a player to play a style, on a tablet and a phone, for a club career in slot 1: start it on his
// page, see him listed under My career → Coaches, play on past the 1st of a month, and stop it.
// Usage: node e2e/style-training.mjs <url> <dir>
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const url = (path) => new URL(path, base)
await fetch(url('/api/saves/1/load?autosave=true'), { method: 'POST' })
const career = await (await fetch(url('/api/career'))).json()
const squad = await (await fetch(url(`/api/clubs/${career.club.id}/players`))).json()
const player = squad.filter((p) => p.position === 'CM').sort((a, b) => a.age - b.age)[0]
const browser = await chromium.launch()
const errors = []
for (const [name, viewport] of [['tablet', { width: 1194, height: 834 }], ['phone', { width: 430, height: 932 }]]) {
  const context = await browser.newContext({ viewport, hasTouch: true, isMobile: true, deviceScaleFactor: 2 })
  const page = await context.newPage()
  page.setDefaultTimeout(20000)
  page.on('pageerror', (e) => errors.push(e.message))
  const look = async (what) => {
    await page.waitForTimeout(400)
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    if (wide > 1) errors.push(`${name} ${what}: the page is ${wide}px too wide`)
    await page.screenshot({ path: `${out}/style-${name}-${what}.png`, fullPage: true })
  }
  await page.goto(url(`/players/${player.id}`).href)
  await page.getByRole('tab', { name: 'Positions & training' }).tap()
  const card = page.getByLabel('Style training', { exact: true })
  await card.getByRole('button', { name: /^Gegenpress/ }).tap()
  await card.getByLabel('What Gegenpress asks of him').waitFor()
  await look('choose')
  await card.getByRole('button', { name: 'Train him in Gegenpress' }).tap()
  await card.getByText('Learning Gegenpress').waitFor()
  await look('learning')
  await page.goto(url('/manager?tab=coaches').href)
  await page.getByText(/Players learning a style \(1 of/).waitFor()
  await look('list')
  if (name === 'tablet') {
    // A sim also stops early (a bid, a job offer): on again, until it's August.
    const status = async () => (await fetch(url('/api/career/sim'))).json()
    const until = `${career.date.slice(0, 4)}-08-02`
    let told
    for (let goes = 0; goes < 12 && !told; goes++) {
      await fetch(url('/api/career/sim'), { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ until }) })
      while ((await status())?.running) await page.waitForTimeout(300)
      told = (await status()).messages.find((m) => m.startsWith('Style training'))
    }
    console.log(told ?? 'no training news')
  }
  await page.goto(url(`/players/${player.id}`).href)
  await page.getByRole('tab', { name: 'Positions & training' }).tap()
  await card.getByText(/of the way/).waitFor()
  await look('later')
  await card.getByRole('button', { name: 'Stop' }).tap()
  await card.getByText(/Choose a style/).waitFor()
  await context.close()
}
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
process.exit(errors.length ? 1 : 0)
