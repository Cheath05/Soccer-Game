// The two sides' colours beside the picture and on the radar: each its shirt, unless that would be lost
// on what's behind it or look like the other side's.

import type { Kit } from './protocol'
import { distance, hex, lightness, mix, rgb } from './rig/kit'

const NOBODY = '#8a94a3'
const APART = 0.2 // how different the two have to look (kit.ts distance)
const GRASS = '#46984a'

/** Lost on the page's dark panels. */
export const onPanel = (c: string) => lightness(c) <= 0.24
/** Lost on the grass. */
export const onGrass = (c: string) => distance(c, GRASS) <= 0.14

/** Both sides' colours on something that hides the shades that are ``lost`` on it. The home side has
 * first choice. */
export function sideColors(kits: [Kit, Kit] | null | undefined, lost: (c: string) => boolean): [string, string] {
  if (!kits) return [NOBODY, NOBODY]
  const [home, away] = kits.map((kit) => {
    const shades = [kit.shirt, kit.second, mix(kit.shirt, '#ffffff', 0.4), '#f4f6f8', '#16181d', '#ffd21f']
    return shades.filter((c) => !lost(c))
  })
  let best: [string, string] = [home[0], away[0]]
  let most = -1
  for (let sum = 0; sum < home.length + away.length - 1; sum++) {
    for (let j = Math.min(sum, away.length - 1); j >= 0 && sum - j < home.length; j--) {
      const pair: [string, string] = [home[sum - j], away[j]]
      const far = apart(...pair)
      if (far >= APART) return pair
      if (far > most) {
        most = far
        best = pair
      }
    }
  }
  return best
}

/** How different two colours look. About one man in twelve can't see red from green, so what they look
 * like to him counts as well, a little less strictly: the sides differ in more than their colours. */
export function apart(a: string, b: string): number {
  return Math.min(distance(a, b), ...BLIND.map((red) => 1.6 * distance(seenBy(a, red), seenBy(b, red))))
}

// how much of what he sees of red and green comes from red (Viénot and others, 1999)
const BLIND = [0.112, 0.293]

function seenBy(c: string, red: number): string {
  const [r, g, b] = rgb(c).map((v) => (v / 255) ** 2.2)
  const y = 255 * (red * r + (1 - red) * g) ** (1 / 2.2)
  return hex([y, y, 255 * b ** (1 / 2.2)])
}

/** The shirt as a small swatch (CSS background): both colours when it has a pattern. */
export function swatch(kit: Kit | undefined): string {
  if (!kit) return NOBODY
  const { shirt, second } = kit
  switch (kit.pattern) {
    case 'plain':
      return shirt
    case 'halves':
      return `linear-gradient(90deg, ${shirt} 50%, ${second} 50%)`
    case 'hoops':
    case 'band':
      return `linear-gradient(180deg, ${shirt} 34%, ${second} 34% 66%, ${shirt} 66%)`
    case 'sash':
      return `linear-gradient(135deg, ${shirt} 36%, ${second} 36% 64%, ${shirt} 64%)`
    default:
      return `linear-gradient(90deg, ${shirt} 34%, ${second} 34% 66%, ${shirt} 66%)`
  }
}
