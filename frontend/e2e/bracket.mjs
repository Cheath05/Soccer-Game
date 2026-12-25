// Whole-tournament brackets at an iPad's two ways up, a phone and a computer, in the career open on the
// server (play it past a tournament first). Usage: node e2e/bracket.mjs <url> <dir> [path name]...
import { chromium } from 'playwright'
import { target } from './target.mjs'

const base = await target(process.argv[2])
const out = process.argv[3] ?? '/tmp'
const pages = process.argv.length > 4 ? process.argv.slice(4) : ['/college?tab=ncaa', '/college?tab=tables&view=bracket', '/college?tab=adt', '/europe?c=UCL']
const SIZES = { ipad: [1376, 1032], 'ipad-small': [1180, 820], 'ipad-upright': [820, 1180], phone: [430, 932], computer: [1600, 1000] }
const browser = await chromium.launch()
const errors = []
for (const [size, [width, height]] of Object.entries(SIZES)) {
  const page = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1.5 })).newPage()
  page.on('pageerror', (e) => errors.push(`${size}: ${e.message}`))
  for (const path of pages) {
    await page.goto(new URL(path, base).href)
    await page.waitForLoadState('networkidle')
    const tree = page.locator('.fs-tree').first()
    if (!(await tree.count())) {
      console.log(`${size} ${path}: no bracket`)
      continue
    }
    const seen = await tree.evaluate((el) => {
      const box = el.parentElement
      const r = (e) => e.getBoundingClientRect()
      const cards = [...el.querySelectorAll('.fs-tree-match')].map(r)
      const touching = cards.filter((a, i) => cards.some((b, j) => i < j && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)).length
      return { matches: cards.length, lines: el.querySelectorAll('path').length, columns: el.querySelectorAll('.fs-tree-head').length, zoom: Number(getComputedStyle(el).zoom).toFixed(2), sideways: box.scrollWidth - box.clientWidth, touching }
    })
    console.log(size, path, JSON.stringify(seen))
    if (seen.touching) errors.push(`${size} ${path}: ${seen.touching} matches overlap`)
    if (seen.sideways > 2 && !size.startsWith('phone')) errors.push(`${size} ${path}: ${seen.sideways}px don't fit`)
    await page.screenshot({ path: `${out}/bracket-${size}-${path.replace(/\W+/g, '-').slice(1)}.png`, fullPage: true })
  }
  await page.close()
}
await browser.close()
if (errors.length) {
  console.error(errors.join('\n'))
  process.exit(1)
}
console.log('no browser errors')
