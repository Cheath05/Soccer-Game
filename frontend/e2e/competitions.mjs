// Every kind of football from every kind of career: a college coach opens the leagues, the cups, Europe
// and results; a club manager opens college results. On a phone and on a computer.
// Usage: node e2e/competitions.mjs <url> <dir>
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const api = async (path, body) => {
  const r = await fetch(new URL(`/api${path}`, base), body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`)
  return r.json()
}
const browser = await chromium.launch()
const errors = []
const careers = [
  ['college', { college_program: 'Wake Forest Demon Deacons' }, ['/league', '/league?show=results', '/cups', '/europe', '/international', '/college?tab=results']],
  ['club', { club_id: 217 }, ['/college?tab=results', '/college?tab=ncaa', '/league?show=results']],
]
for (const [kind, who, paths] of careers) {
  await api('/saves/1/new', { ...who, manager_name: 'Test' })
  for (const [name, viewport] of [['phone', { width: 430, height: 932 }], ['ipad', { width: 1180, height: 820 }], ['computer', { width: 1400, height: 900 }]]) {
    const page = await (await browser.newContext({ viewport })).newPage()
    page.on('pageerror', (e) => errors.push(e.message))
    // (no All-Division Tournament outside a career that began at a college: a 404 is its answer)
    page.on('response', (r) => r.status() >= 400 && !r.url().endsWith('/all-division') && errors.push(`${kind} ${name}: ${r.status()} ${r.url()}`))
    for (const path of paths) {
      await page.goto(new URL(path, base).href)
      await page.waitForLoadState('networkidle')
      const what = path.replace(/\W+/g, '-').slice(1)
      if (path.includes('results')) {
        const card = page.locator('.mantine-Card-root[aria-label$=" results"]')
        await card.waitFor()
        const day = await card.locator('p').first().innerText()
        await page.getByRole('button', { name: 'Later matches' }).click()
        await page.waitForFunction((was) => !document.querySelector('.mantine-Card-root[aria-label$=" results"]')?.textContent?.includes(was), day)
      } else await page.locator('h2').first().waitFor()
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      if (wide > 1) errors.push(`${kind} ${name} ${path}: the page is ${wide}px too wide`)
      await page.screenshot({ path: `${out}/competitions-${kind}-${name}-${what}.png` })
    }
    await page.close()
  }
}
await browser.close()
if (errors.length) {
  console.error(errors.join('\n'))
  process.exit(1)
}
console.log('no browser errors')
