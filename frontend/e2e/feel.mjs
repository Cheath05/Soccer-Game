// How a match played as one man feels: how soon he answers the stick, how quickly he's flat out, stops and
// turns, how far the picture's idea of where he is strays from the match's, and how evenly it's drawn. And
// pictures of the aiming guides, with somebody who plays a bit.
// Usage: node e2e/feel.mjs <url> <dir> [college]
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
await page.addInitScript(() => {
  const buttons = Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 }))
  window.pad = { id: 'DualSense Wireless Controller', connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons }
  navigator.getGamepads = () => [window.pad]
  window.told = [] // what the page says of where he is...
  window.heard = null // ...and what it was last told
  const send = WebSocket.prototype.send
  WebSocket.prototype.send = function (data) {
    if (!this.listened) {
      this.listened = true
      this.addEventListener('message', (e) => {
        const m = JSON.parse(e.data)
        if (m.own) window.heard = m.own
      })
    }
    const m = JSON.parse(data)
    if (m.type === 'pad') window.told.push({ now: performance.now(), stick: [m.x, m.y], me: m.me })
    return send.call(this, data)
  }
})
const stick = (x, y) => page.evaluate(([x, y]) => ((window.pad.axes = [x, y, 0, 0]), (window.turned = performance.now())), [x, y])
const button = (n, down) => page.evaluate(([n, down]) => void (window.pad.buttons[n] = { pressed: down, touched: down, value: down ? 1 : 0 }), [n, down])
const [CROSS, CIRCLE, TRIANGLE, L1, R2] = [0, 1, 3, 4, 7]
const wait = (ms) => page.waitForTimeout(ms)
const shot = (name) => page.screenshot({ path: `${out}/${name}.png` })

const who = college ? { college_program: 'Indiana Hoosiers' } : { club_id: 1 }
await page.goto(new URL('/start', base).href)
await page.evaluate((who) => fetch('/api/saves/1/new', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ manager_name: 'Test', ...who }) }), who)
await page.goto(new URL('/play', base).href)
await page.getByText('Finds the best man').waitFor()
await page.screenshot({ path: `${out}/f0-setup.png`, fullPage: true })
await page.getByRole('button', { name: 'Play', exact: true }).click()
await page.getByRole('button', { name: 'Kick off' }).waitFor({ timeout: 30000 })
await wait(500)
await page.getByRole('button', { name: 'Kick off' }).click()
await page.waitForFunction(() => window.heard?.stage === 'on' && window.heard.free, null, { timeout: 30000 })
await wait(700)

/** From the stick going over: seconds until what he does meets ``done``. */
const after = (done, most = 2500) =>
  page.evaluate(
    async ([done, most]) => {
      const is = new Function('v', 'top', `return ${done}`)
      const from = window.turned
      const n = window.told.length
      while (performance.now() - from < most) {
        await new Promise(requestAnimationFrame)
        const hit = window.told.slice(n).find((t) => t.me && is(t.me.slice(3), window.heard.legs?.top ?? 8))
        if (hit) return Math.round(hit.now - from)
      }
      return null
    },
    [done, most],
  )
const feel = { answers: [], flat: [], stops: [], turns: [] }
for (let i = 0; i < 14 && feel.stops.length < 6; i++) {
  await stick(0, 0)
  await wait(700)
  if (!(await page.evaluate(() => window.heard?.free))) continue
  const way = i % 2 ? -1 : 1
  await button(R2, true)
  await stick(0, way)
  feel.answers.push(await after('Math.hypot(...v) > 0.4'))
  feel.flat.push(await after('Math.hypot(...v) > 0.9 * top'))
  await stick(1, 0)
  feel.turns.push(await after('v[0] > 4 && Math.abs(v[1]) < 1.5'))
  await wait(300)
  await stick(0, 0)
  feel.stops.push(await after('Math.hypot(...v) < 0.3'))
}
console.log('milliseconds, from the stick to: ', JSON.stringify(feel))
const middle = (list) => list.filter((v) => v !== null).sort((a, b) => a - b)[Math.floor(list.filter((v) => v !== null).length / 2)]
for (const [what, most] of [['answers', 90], ['flat', 800], ['stops', 450], ['turns', 450]]) if (!(middle(feel[what]) <= most)) errors.push(`${what}: ${middle(feel[what])} ms`)

// how evenly it's drawn
const frames = await page.evaluate(async () => {
  const gaps = []
  let last = await new Promise(requestAnimationFrame)
  while (gaps.length < 240) {
    const now = await new Promise(requestAnimationFrame)
    gaps.push(now - last)
    last = now
  }
  return gaps.sort((a, b) => a - b)
})
console.log(`a picture every ${frames[120].toFixed(1)} ms, ${frames[228].toFixed(1)} at the slowest twentieth`)

// and somebody who plays a bit
const seen = { pass: 0, through: 0, shot: 0, high: 0 }
const until = Date.now() + 75000
let [calls, answered] = [0, 0]
while (Date.now() < until && Math.min(seen.pass, seen.through, seen.shot) < 2) {
  const own = await page.evaluate(() => window.heard)
  if (!own || own.stage !== 'on' || !own.free) {
    await wait(100)
    continue
  }
  if (own.has_it) {
    await button(R2, true)
    await stick(1, 0)
    await wait(200)
    const kind = seen.shot < 2 && seen.pass > 0 ? 'shot' : seen.through < 2 && seen.pass > 0 ? 'through' : 'pass'
    const what = { shot: CIRCLE, through: TRIANGLE, pass: CROSS }[kind]
    await stick(0.8, (seen[kind] % 2 ? 1 : -1) * 0.6)
    await button(what, true)
    await wait(260)
    const aim = await page.evaluate(() => window.heard.aim)
    if (aim) {
      if (aim.high) seen.high++
      await shot(`f-${kind}${++seen[kind]}`)
    }
    await button(what, false)
    await stick(0, 0)
    await wait(500)
  } else if (own.ours) {
    await stick(0, 0)
    await button(R2, false)
    await button(L1, true) // he takes up his position
    await wait(900)
    await button(L1, false)
    await button(CROSS, true)
    await wait(80)
    await button(CROSS, false)
    calls++
    const got = await page.waitForFunction(() => window.heard.has_it, null, { timeout: 2200 }).catch(() => null)
    if (got) answered++
  } else {
    await stick(0, 0)
    await button(CROSS, true)
    await wait(700)
    await button(CROSS, false)
    await button(CIRCLE, true)
    await wait(80)
    await button(CIRCLE, false)
    await wait(200)
  }
}
console.log(`guides seen: ${JSON.stringify(seen)}, calls ${calls}, answered ${answered}`)
if (!seen.pass) errors.push('no guide for a pass was ever seen')
// the menu
await stick(0, 0)
await page.keyboard.press('Escape')
await page.getByRole('button', { name: 'Pause' }).click({ timeout: 3000 }).catch(() => undefined)
await page.getByRole('button', { name: /^Passing help: Assisted/ }).click()
await page.getByRole('button', { name: /^Passing help: Semi/ }).waitFor()
await shot('f-menu')
console.log(errors.length ? `ERRORS:\n${errors.join('\n')}` : 'no browser errors')
await browser.close()
process.exit(errors.length ? 1 : 0)
