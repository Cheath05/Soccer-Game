// The Coaches tab of My career and the playing styles on the Tactics page, on a tablet and a phone, for a
// career already loaded in slot 1 whose manager has savings. Hires a coach and lets one go.
// Usage: node e2e/coaches.mjs <url> <dir>
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
await fetch(new URL('/api/saves/1/load?autosave=true', base), { method: 'POST' })
const browser = await chromium.launch()
const errors = []
for (const [name, viewport] of [['tablet', { width: 1194, height: 834 }], ['phone', { width: 430, height: 932 }]]) {
  const context = await browser.newContext({ viewport, hasTouch: true, isMobile: true, deviceScaleFactor: 2 })
  const page = await context.newPage()
  page.on('pageerror', (e) => errors.push(e.message))
  const look = async (what) => {
    await page.waitForTimeout(400)
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    if (wide > 1) errors.push(`${name} ${what}: the page is ${wide}px too wide`)
    await page.screenshot({ path: `${out}/coaches-${name}-${what}.png`, fullPage: true })
  }
  await page.goto(new URL('/manager?tab=coaches', base).href)
  await page.getByText('Looking for work').waitFor()
  await look('coaches')
  if (name === 'phone') {
    const hire = page.getByRole('button', { name: 'Hire', exact: true, disabled: false })
    if (await hire.count()) {
      await hire.first().tap()
      await page.getByText('(2 of 2)').waitFor()
      await look('two')
    }
    await page.getByRole('button', { name: 'Let go' }).first().tap()
    await page.getByRole('button', { name: /^Pay .* and part$/ }).tap()
    await page.getByRole('button', { name: /^Pay .* and part$/ }).waitFor({ state: 'detached' })
  }
  await page.goto(new URL('/tactics', base).href)
  await page.getByText('Playing style').first().waitFor()
  await page.getByRole('radiogroup', { name: 'Playing style' }).scrollIntoViewIfNeeded()
  await look('tactics')
  await context.close()
}
await browser.close()
console.log(errors.length ? errors.join('\n') : 'no browser errors')
process.exit(errors.length ? 1 : 0)
