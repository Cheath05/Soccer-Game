// The live match in full screen on a tablet, both ways up, and on a computer.
// Usage: node e2e/fullscreen.mjs <url> <dir>
import { chromium } from 'playwright'
import { toMatchDay } from './flow.mjs'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const browser = await chromium.launch()
const context = await browser.newContext({ viewport: { width: 1194, height: 810 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 })
const page = await context.newPage()
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
const shot = (name) => page.screenshot({ path: `${out}/${name}.png` })
const fills = async (what) => {
  await page.waitForTimeout(500)
  const { width, height } = page.viewportSize()
  const box = await page.locator('canvas').boundingBox()
  if (!box || box.width < width - 1 || box.height < height - 75) errors.push(`${what}: the picture is ${JSON.stringify(box)} in ${width}x${height}`)
  const wide = await page.locator('.fs-live-controls').evaluate((bar) => bar.scrollWidth - bar.clientWidth)
  if (wide > 1) errors.push(`${what}: the controls are ${wide}px too wide`)
}

await page.goto(new URL('/start', base).href)
await page.getByText('New career').waitFor()
await page.getByPlaceholder('Your name').fill('Test')
await page.getByPlaceholder(/^Find a club/).fill('Liverpool')
await page.getByRole('option', { name: /^Liverpool/ }).first().click()
await page.getByRole('button', { name: /^Start with/ }).click()
await toMatchDay(page)
await page.getByRole('button', { name: 'Watch match' }).tap()
await page.getByRole('button', { name: 'Play' }).tap({ timeout: 30000 })
await page.waitForTimeout(1500)
await shot('f1-page')
await page.getByRole('button', { name: 'Full screen' }).tap()
await fills('a tablet')
await shot('f2-tablet')
await page.getByRole('button', { name: 'Match', exact: true }).tap()
await page.getByRole('tab', { name: 'Tactics' }).tap()
await page.waitForTimeout(400)
await shot('f3-panel')
await page.getByRole('button', { name: 'Back to the picture' }).tap()
await page.setViewportSize({ width: 834, height: 1170 })
await fills('a tablet upright')
await shot('f4-upright')
await page.getByRole('button', { name: 'Picture and sound' }).tap()
await page.getByText('Tactical', { exact: true }).tap()
await page.keyboard.press('Escape')
await page.waitForTimeout(700)
await shot('f5-upright-tactical')
if (!(await page.getByRole('button', { name: 'Match', exact: true }).isVisible())) errors.push('Escape for the menu left full screen too')
await page.getByRole('button', { name: 'Full screen' }).tap()
await page.waitForTimeout(400)
if (await page.getByRole('button', { name: 'Match', exact: true }).isVisible()) errors.push('Full screen again did not go back')
await shot('f6-back')
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
process.exit(errors.length ? 1 : 0)
