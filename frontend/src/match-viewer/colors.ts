// A side's colour on the page round the picture: its shirt, or its trim where the shirt would be lost
// on a dark panel.

import type { Kit } from './protocol'
import { lightness, mix } from './rig/kit'

export function sideColor(kit: Kit | undefined): string {
  if (!kit) return '#8a94a3'
  if (lightness(kit.shirt) > 0.24) return kit.shirt
  return lightness(kit.second) > 0.24 ? kit.second : mix(kit.shirt, '#ffffff', 0.4)
}

/** The shirt as a small swatch (CSS background): both colours when it has a pattern. */
export function swatch(kit: Kit | undefined): string {
  if (!kit) return '#8a94a3'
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
