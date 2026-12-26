// A match played as one man, with a controller made up here (the browser is told it's a DualSense):
// setting it up, moving and passing, the pause menu worked by its buttons, short halves' clock, half-time,
// the end, and then the moments. ``college``: in a college coach's career, on an iPad.
// Usage: node e2e/play.mjs <url> <dir> [college]
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const college = process.argv[4] === 'college'
const browser = await chromium.launch()
const context = await browser.newContext({ viewport: college ? { width: 1376, height: 1032 } : { width: 956, height: 440 }, hasTouch: true, deviceScaleFactor: 2 })
const page = await context.newPage()
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
const shot = (name) => page.screenshot({ path: `${out}/${name}.png` })
await page.addInitScript(() => {
  const buttons = Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 }))
  window.pad = { id: 'DualSense Wireless Controller', connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons }
  navigator.getGamepads = () => [window.pad]
})
const stick = (x, y) => page.evaluate(([x, y]) => void (window.pad.axes = [x, y, 0, 0]), [x, y])
const button = (n, down) => page.evaluate(([n, down]) => void (window.pad.buttons[n] = { pressed: down, touched: down, value: down ? 1 : 0 }), [n, down])
const press = async (n, ms = 80) => {
  await button(n, true)
  await page.waitForTimeout(ms)
  await button(n, false)
  await page.waitForTimeout(80)
}
const [CROSS, CIRCLE, OPTIONS, R2] = [0, 1, 9, 7]

await page.goto(new URL('/start', base).href)
await page.getByText('New career').waitFor()
const began = await page.evaluate(async (college) => {
  const who = college ? { college_program: 'Indiana Hoosiers' } : { club_id: 1 }
  const made = await fetch('/api/saves/1/new', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ manager_name: 'Test', ...who }) })
  return [made.status, JSON.stringify(who)]
}, college)
console.log(`career: ${began}`)
await page.goto(new URL('/', base).href)
await page.getByRole('link', { name: 'Play a match as one of your players' }).click()
await page.getByRole('status').filter({ hasText: 'DualSense connected' }).waitFor()
await shot('p1-setup')
await page.getByRole('button', { name: 'Play', exact: true }).click()
await page.getByRole('button', { name: 'Kick off' }).waitFor({ timeout: 30000 })
await page.waitForTimeout(800)
await shot('p2-ready')

const clock = () => page.getByLabel('Match clock').innerText()
const seconds = (text) => text.split('+').map((part) => part.trim().split(':').reduce((all, n) => all * 60 + Number(n), 0)).reduce((a, b) => a + b, 0)
const me = () => page.evaluate(() => document.querySelector('.fs-play-him')?.textContent)
await press(CROSS) // the first button is lit
await page.locator('.fs-play-him').waitFor()
await stick(1, 0)
await button(R2, true)
const [t0, c0] = [Date.now(), seconds(await clock())]
await page.waitForTimeout(3000)
await shot('p3-running')
await button(CIRCLE, true)
await page.waitForTimeout(500)
await shot('p4-power')
await button(CIRCLE, false)
for (let i = 0; i < 12; i++) {
  await stick(Math.cos(i), Math.sin(i))
  await press(i % 3 === 0 ? CIRCLE : CROSS, 150)
  await page.waitForTimeout(500)
  if (i % 4 === 1) await shot(`p5-play${i}`)
}
const [t1, c1] = [Date.now(), seconds(await clock())]
const rate = (c1 - c0) / ((t1 - t0) / 1000)
console.log(`${await me()}: the clock went at ${rate.toFixed(1)} times life`)
if (rate < 4 || rate > 20) errors.push(`the clock went at ${rate.toFixed(1)} times life`)

// the pause menu, by its buttons
await stick(0, 0)
await press(OPTIONS)
await page.getByRole('dialog', { name: 'Paused' }).waitFor()
const stopped = await clock()
await press(13) // down, to Show the buttons
await press(CROSS)
await page.getByText('Finesse shot').waitFor()
await shot('p6-paused')
if ((await clock()) !== stopped) errors.push('the clock went on in the pause')
await press(OPTIONS)
await page.getByRole('dialog').waitFor({ state: 'hidden' })
// gone, and back
await page.evaluate(() => void (navigator.getGamepads = () => [null]))
await page.getByRole('dialog', { name: 'The controller has gone' }).waitFor()
await page.evaluate(() => void (navigator.getGamepads = () => [window.pad]))
await page.getByRole('dialog', { name: 'Paused' }).waitFor()
await press(CROSS)

// on to half-time, with him kept busy
for (let i = 0; !(await page.getByRole('button', { name: 'Second half' }).count()); i++) {
  if (i > 700) throw new Error('half-time never came')
  await stick(Math.cos(i / 3), Math.sin(i / 3))
  await press(i % 5 === 0 ? CIRCLE : CROSS, 100)
  await page.waitForTimeout(300)
  if (i % 100 === 50) await shot(`p7-half${i}`)
}
console.log(`half-time ${((Date.now() - t0) / 60000).toFixed(1)} minutes after kick-off`)
await stick(0, 0)
await page.waitForTimeout(1200) // the card takes no notice of a button pressed as the whistle goes
const lit = await page.getByRole('button', { name: 'Second half' }).boundingBox()
if (!lit || lit.y + lit.height > page.viewportSize().height) errors.push('the button at half-time is out of sight')
await shot('p8-half-time')
await press(CROSS)
await page.locator('.fs-play-him').waitFor()
await page.waitForTimeout(2500)
await shot('p9-second')
await press(OPTIONS)
await page.getByRole('button', { name: 'Skip to the result' }).click()
await page.getByRole('dialog', { name: 'Full time' }).waitFor({ timeout: 60000 })
await shot('p10-over')

// and the moments
await page.getByRole('button', { name: 'Change player or opponent' }).click()
await page.getByText('Your moments', { exact: true }).click()
await page.getByRole('button', { name: 'Play', exact: true }).click()
await page.getByRole('button', { name: 'Kick off' }).waitFor({ timeout: 30000 })
await press(CROSS)
await page.getByText(/^Moment 1/).waitFor({ timeout: 60000 })
await shot('p11-moment')
await page.locator('.fs-play-hints').waitFor({ timeout: 10000 })
await stick(1, 0)
await page.waitForTimeout(1500)
await shot('p12-moment-on')
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
process.exit(errors.length ? 1 : 0)
