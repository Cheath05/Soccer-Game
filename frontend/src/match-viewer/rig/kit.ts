// Adapted from CFB Coach's rig/kit.ts and pixel/palette.ts. Colours: a kit and a man's own looks as the
// painter wants them (raster.ts), each material in a run of tones from its shadow to its light.

import type { Kit } from '../protocol'
import type { Look } from './look'

/** What a surface is made of. */
export const M = {
  none: 0,
  shirt: 1,
  second: 2, // the pattern's other colour
  sleeveL: 3,
  sleeveR: 4,
  trim: 5, // cuffs and collar
  number: 6,
  shorts: 7,
  stripe: 8, // down the side of the shorts
  sock: 9,
  band: 10, // the turned-down top of a sock
  boot: 11,
  sole: 12,
  skin: 13,
  hair: 14,
  stubble: 15,
  eye: 16,
  glove: 17,
  white: 18, // the ball
  black: 19, // its panels, a whistle
  flagA: 20,
  flagB: 21,
  card: 22,
  wood: 23,
} as const
const MATERIALS = 24
export const TONES = 48

/** Every material's tones, laid end to end. */
export interface Paint {
  r: Uint8Array
  g: Uint8Array
  b: Uint8Array
}

type RGB = readonly [number, number, number]

export const INKS = { edge: [13, 20, 17] as RGB }

export function rgb(hex: string): RGB {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

export function hex(c: RGB): string {
  return `#${c.map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('')}`
}

/** ``b`` mixed into ``a`` by ``k``. */
export function mix(a: string, b: string, k: number): string {
  const x = rgb(a)
  const y = rgb(b)
  return hex([x[0] + (y[0] - x[0]) * k, x[1] + (y[1] - x[1]) * k, x[2] + (y[2] - x[2]) * k])
}

/** How light a colour is, 0 to 1. */
export function lightness(c: string): number {
  const [r, g, b] = rgb(c)
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255
}

/** How far apart two colours look, roughly (0 the same, 1 black and white). */
export function distance(a: string, b: string): number {
  const x = rgb(a)
  const y = rgb(b)
  const m = (x[0] + y[0]) / 2
  const [dr, dg, db] = [x[0] - y[0], x[1] - y[1], x[2] - y[2]]
  return Math.sqrt((2 + m / 256) * dr * dr + 4 * dg * dg + (2 + (255 - m) / 256) * db * db) / 765
}

/** A colour's four tones: in shadow, shaded, itself, lit. Shadows lean blue and lights warm; one
 * that's nearly black gets lighter tones instead, so its shape still shows. */
export function tones(c: string, gloss = 0.24): [string, string, string, string] {
  const l = lightness(c)
  if (l < 0.16) return [mix(c, '#04060b', 0.5), c, mix(c, '#5d677c', 0.2), mix(c, '#a3aec4', 0.42)]
  const pale = l > 0.8
  return [mix(c, '#0b1024', pale ? 0.42 : 0.52), mix(c, '#161d38', pale ? 0.2 : 0.27), c, mix(c, '#fffaec', pale ? 0.7 : gloss)]
}

function lay(p: Paint, m: number, run: readonly [string, string, string, string]) {
  const c = run.map(rgb)
  for (let i = 0; i < TONES; i++) {
    const k = (i / (TONES - 1)) * 3
    const a = Math.min(2, Math.floor(k))
    const f = k - a
    const o = m * TONES + i
    p.r[o] = c[a][0] + (c[a + 1][0] - c[a][0]) * f
    p.g[o] = c[a][1] + (c[a + 1][1] - c[a][1]) * f
    p.b[o] = c[a][2] + (c[a + 1][2] - c[a][2]) * f
  }
}

/** What an outfield player, a keeper or an official wears. */
export interface Dress {
  kit: Kit
  keeper: boolean
}

/** Every material for a man in ``kit`` who looks like ``look``. */
export function paintFor(kit: Kit, keeper: boolean, look: Look): Paint {
  const n = MATERIALS * TONES
  const p: Paint = { r: new Uint8Array(n), g: new Uint8Array(n), b: new Uint8Array(n) }
  const shirt = keeper ? kit.keeper.shirt : kit.shirt
  const second = keeper ? mix(kit.keeper.shirt, lightness(kit.keeper.shirt) > 0.5 ? '#101318' : '#ffffff', 0.3) : kit.second
  const number = keeper ? kit.keeper.number : kit.number
  const shorts = keeper ? mix(kit.keeper.shirt, '#101318', lightness(kit.keeper.shirt) > 0.5 ? 0.72 : 0.35) : kit.shorts
  const socks = keeper ? kit.keeper.shirt : kit.socks
  const cloth = 0.24
  lay(p, M.shirt, tones(shirt, cloth))
  lay(p, M.second, tones(second, cloth))
  // sleeves: the pattern's colour on a shirt with other sleeves, and half and half on halves
  const sleeves = !keeper && kit.pattern === 'sleeves'
  const halves = !keeper && kit.pattern === 'halves'
  lay(p, M.sleeveL, tones(sleeves ? second : shirt, cloth))
  lay(p, M.sleeveR, tones(sleeves || halves ? second : shirt, cloth))
  const trim = distance(second, shirt) > 0.12 ? second : number
  lay(p, M.trim, tones(sleeves ? shirt : trim, cloth))
  lay(p, M.number, tones(number, 0.1))
  lay(p, M.shorts, tones(shorts, cloth))
  lay(p, M.stripe, tones(distance(shirt, shorts) > 0.12 ? shirt : trim, cloth))
  lay(p, M.sock, tones(socks, cloth))
  lay(p, M.band, tones(distance(trim, socks) > 0.12 ? trim : distance(shirt, socks) > 0.12 ? shirt : number, cloth))
  lay(p, M.boot, tones(look.boots, 0.45))
  lay(p, M.sole, tones(mix(look.boots, '#1a1c22', 0.6)))
  const [skin, shade] = SKINS[look.skin]
  lay(p, M.skin, [mix(shade, '#1c0f12', 0.42), shade, skin, mix(skin, '#fff1de', 0.3)])
  lay(p, M.hair, tones(look.hair === 'buzz' ? mix(look.hairColor, skin, 0.35) : look.hairColor, 0.3))
  lay(p, M.stubble, tones(mix(skin, look.hairColor, 0.42), 0.1))
  lay(p, M.eye, tones('#181216', 0))
  lay(p, M.glove, tones(lightness(shirt) > 0.62 ? '#1d2027' : '#f2f3f5', 0.2))
  lay(p, M.white, tones('#fbfbf8', 0.2))
  lay(p, M.black, tones('#1b1d24', 0.2))
  lay(p, M.flagA, tones('#f7d417', 0.2))
  lay(p, M.flagB, tones('#e8391f', 0.2))
  lay(p, M.card, tones(look.card ?? '#f7d417', 0.1))
  lay(p, M.wood, tones('#d8cba4', 0.2))
  return p
}

/** Skin tones with their shaded sides, light to dark. */
export const SKINS: readonly (readonly [string, string])[] = [
  ['#f2c9a8', '#c88f6e'],
  ['#e9b893', '#bb7f5b'],
  ['#d49f74', '#a06d47'],
  ['#b27c51', '#7f5231'],
  ['#8a5a38', '#5d3820'],
  ['#5f3c27', '#3c2316'],
]
