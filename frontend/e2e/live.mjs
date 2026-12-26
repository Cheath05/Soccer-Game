// Starts a career, goes to match day and watches the live match: speed controls, both views of the
// pitch with a player's card in each, half-time changes, the subs panel, a replay if there has been
// a goal or a big chance, then an instant finish and the report.
// Usage: node e2e/live.mjs <url> <dir>
import { chromium } from 'playwright'
import { toMatchDay } from './flow.mjs'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
// With no career open yet, "is a career open?" answers 409: the browser logs that as an error.
const expected = (m) => /409/.test(m.text()) && m.location().url.endsWith('/api/career')
page.on('console', (m) => m.type() === 'error' && !expected(m) && errors.push(m.text()))
const shot = (name) => page.screenshot({ path: `${out}/${name}.png` })

// /start shows the start page even when the server still has a career open (from an
// earlier script, say), where / would show that career's dashboard.
await page.goto(new URL('/start', base).href)
await page.getByText('New career').waitFor()
await page.getByPlaceholder('Your name').fill('Alex')
// The club is picked from a dropdown: type to find it, then pick it.
await page.getByPlaceholder(/^Find a club/).fill('Liverpool')
await page.getByRole('option', { name: /^Liverpool/ }).first().click()
await page.getByRole('button', { name: /^Start with/ }).click()
await toMatchDay(page)
await page.getByRole('button', { name: 'Watch match' }).click()
await page.getByRole('button', { name: 'Play' }).waitFor({ timeout: 30000 })
await page.waitForTimeout(1000)
await shot('10-live-kickoff')

// It opens on the highlights. The rest of this is about the whole match, which is a click away and
// is remembered.
const showing = (name) => page.getByRole('radio', { name }).waitFor({ state: 'attached' }).then(() => page.getByRole('radio', { name }).isChecked())
if (!(await showing('Highlights'))) errors.push('the match did not open on Highlights')
await page.getByText('Full match', { exact: true }).click()
await page.waitForTimeout(500)
if (!(await showing('Full match'))) errors.push('Full match did not take')
if (!(await page.evaluate(() => localStorage.getItem('footsim.live')))?.includes('"show":"full"')) errors.push('Full match was not remembered')

// 1x: a half in about five minutes, slowly for attacks and shots and quickly in between.
await page.getByRole('button', { name: 'Play' }).click()
await page.waitForTimeout(5000)
const clockAt1x = await page.getByLabel('Match clock').innerText()
console.log(`clock after 5 s at 1x: ${clockAt1x}`)
await shot('11-live-1x')

// The picture never skips ahead (play-test, 30 Sep: slowing down from 8x made it jump 13-18
// match seconds). Sample the match time the pitch is drawing after going back to 1x, against how
// fast the match is meant to be going there (its pace changes with the play).
const pitch = page.locator('canvas')
const drawn = () => pitch.evaluate((c) => Number(c.dataset.t))
const moment = () => pitch.evaluate((c) => ({ t: Number(c.dataset.t), rate: Number(c.dataset.rate), at: performance.now() / 1000 }))
await page.getByText('8×').click()
await page.waitForTimeout(1500)
await page.getByText('1×', { exact: true }).click()
await page.waitForTimeout(300) // the server's next message brings the new speed
let previous = await moment()
let worst = -Infinity
for (let i = 0; i < 30; i++) {
  await page.waitForTimeout(100)
  const now = await moment()
  worst = Math.max(worst, now.t - previous.t - Math.max(now.rate, previous.rate) * (now.at - previous.at))
  previous = now
}
console.log(`furthest ahead of its pace in ~100 ms after slowing from 8x to 1x: ${worst.toFixed(1)} match s`)
if (!(worst <= 3)) errors.push(`the picture jumped ${worst.toFixed(1)} match seconds after slowing down`)

// The match from the side (as it opens) and from above: a click on a player opens his card in both.
// The men move, so a grid of points round the middle is tried until one lands on somebody.
const card = page.getByText(/Fitness at kick-off/)
const clickPlayer = async (view) => {
  const box = await pitch.boundingBox()
  for (const fy of [0.55, 0.65, 0.45, 0.75, 0.38]) {
    for (const fx of [0.5, 0.42, 0.58, 0.34, 0.66, 0.74]) {
      await pitch.click({ position: { x: box.width * fx, y: box.height * fy } })
      if (await card.count()) return console.log(`${view}: a click opened a player's card`)
    }
  }
  errors.push(`${view}: no click on the pitch opened a player's card`)
}
await clickPlayer('broadcast')
await shot('11a-live-broadcast-card')
await page.getByText('Tactical', { exact: true }).click()
await page.waitForTimeout(500)
await clickPlayer('tactical')
await shot('11b-live-tactical-card')
await page.getByText('Broadcast', { exact: true }).click()
await page.getByRole('button', { name: 'Picture and sound' }).click()
await page.getByRole('switch', { name: "Everyone's name" }).click()
await page.waitForTimeout(400)
await shot('11c-live-names')
await page.getByRole('switch', { name: "Everyone's name" }).click()
await page.keyboard.press('Escape')

// On to half-time at 8x. A goal holds the picture for a few seconds with a banner naming the
// scorer; if one comes, check the picture stands still meanwhile (goals are up to the match).
await page.getByText('8×').click()
const halfTime = page.getByRole('button', { name: 'Start second half' })
const banner = page.getByRole('status', { name: 'Goal' })
let goalSeen = false
// Polls for up to ``ms`` (or until ``stop()``); on a goal, checks the picture holds still.
const watchForGoal = async (ms, stop) => {
  for (let waited = 0; waited < ms && !goalSeen && !(await stop()); waited += 100) {
    if (await banner.isVisible()) {
      goalSeen = true
      const at = await drawn()
      await page.waitForTimeout(1000)
      const later = await drawn()
      await shot('12a-live-goal')
      console.log(`goal banner: ${(await banner.innerText()).replace(/\n/g, ' | ')}`)
      if (Math.abs(later - at) > 0.5) errors.push(`the picture moved ${later - at} match s during a goal pause`)
    }
    await page.waitForTimeout(100)
  }
}
await watchForGoal(90000, () => halfTime.isVisible())
await halfTime.waitFor({ timeout: 90000 })
await shot('12-live-half-time')

await page.getByRole('tab', { name: 'Tactics' }).click()
await page.getByRole('combobox', { name: 'Formation' }).click()
await page.getByRole('option', { name: /4-2-3-1/ }).click()
// Hand the tactics to the assistant. The box shows the server's state, so wait for it to
// confirm rather than expecting it to flip on the click itself.
const assistant = page.getByRole('checkbox', { name: /Assistant adjusts tactics/ })
const settles = async (want) => {
  for (let i = 0; i < 30; i++) {
    if ((await assistant.isChecked()) === want) return
    await page.waitForTimeout(100)
  }
  throw new Error(`assistant toggle did not become ${want ? 'on' : 'off'}`)
}
await assistant.click()
await settles(true)
await shot('13a-live-tactics-assistant')
await assistant.click()
await settles(false)
await page.getByRole('tab', { name: 'Subs' }).click()
await page.waitForTimeout(500)
await shot('13-live-subs-at-half-time')
await page.getByRole('button', { name: 'Start second half' }).click()
await page.waitForTimeout(4000)

if (!goalSeen) await watchForGoal(30000, async () => false) // goals are up to the match
console.log(goalSeen ? 'goal pause checked' : 'no goal seen to check the pause on')

// Watch again: the last goal or big chance, if there has been one. The match is paused meanwhile and
// goes on from the same place.
await page.getByText('1×', { exact: true }).click()
await page.waitForTimeout(1500)
const again = page.getByRole('button', { name: 'Watch again' })
if (await again.isEnabled()) {
  await again.click()
  await page.getByRole('menuitem').first().click()
  await page.getByText('REPLAY').waitFor({ timeout: 5000 })
  await page.waitForTimeout(500)
  // where the match was, and how far the replay has got (0 to 1)
  const at = await drawn()
  const clock = page.getByLabel('Match clock')
  const waits = await clock.innerText()
  const shown = () => pitch.evaluate((c) => Number(c.dataset.replay || NaN))
  const from = await shown()
  await page.waitForTimeout(2500)
  const to = await shown()
  await shot('14-live-replay')
  console.log(`replay: ${(await page.locator('.fs-live-replay').innerText()).replace(/\n/g, ' | ')}, from ${from} to ${to}`)
  if (!(to > from)) errors.push(`the replay stood still at ${from}`)
  if ((await clock.innerText()) !== waits) errors.push('the match moved on behind the replay')
  const back = Date.now()
  await page.getByRole('button', { name: 'Back to the match' }).click()
  await page.getByRole('button', { name: 'Pause' }).waitFor({ timeout: 5000 }) // playing again, as it was
  await page.waitForTimeout(500)
  const gap = (await drawn()) - at
  const most = (42 * (Date.now() - back)) / 1000 // as quickly as a match ever goes at 1x
  if (!(gap >= 0 && gap <= most)) errors.push(`the match went on ${gap} match s from where the replay started, not up to ${most}`)
} else console.log('no goal or big chance to watch again')

await page.getByRole('button', { name: 'Instant result' }).click()
await page.getByRole('button', { name: 'Match report' }).waitFor({ timeout: 60000 })
await shot('15-live-end')
await page.getByRole('button', { name: 'Match report' }).click()
await page.getByText('Statistics').waitFor({ timeout: 30000 })
await page.screenshot({ path: `${out}/16-live-report.png`, fullPage: true })
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
if (errors.length) process.exitCode = 1
