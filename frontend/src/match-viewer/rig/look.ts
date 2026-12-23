// Who a man is to look at: his height and build, skin, hair and boots, worked out from his player id,
// so the same player looks the same in every match. Pictures only: none of it is in the game's data,
// so it says nothing about the real person.

export type Hair = 'bald' | 'buzz' | 'short' | 'quiff' | 'curly' | 'afro' | 'long' | 'tail' | 'ridge' | 'bun'

export interface Look {
  tall: number // his height against a man of 1.80 m
  wide: number // how broad he is
  skin: number // in kit.ts SKINS
  hair: Hair
  hairColor: string
  beard: 0 | 1 | 2 // none, stubble, a beard
  headband: boolean
  boots: string
  sleeves: boolean // long sleeves
  left: boolean // kicks with his left
  habit: number // how he stands about, celebrates and so on (0-99)
  card?: string // an official's card, as he shows it
}

const DARK = ['#17120f', '#1e1613', '#2a1c14']
const MIXED = ['#2a1c14', '#3d291b', '#5b3b22', '#7c5530', '#a87a42', '#c9a05c', '#8f3f1d', '#6d6a66']
const BOOTS = ['#f4f5f7', '#15171c', '#e8f23a', '#ff5a2a', '#ff3d7f', '#2fd4ff', '#d8202a', '#15171c', '#f4f5f7', '#3fe08a']
const CROPS: Hair[] = ['short', 'short', 'short', 'quiff', 'quiff', 'buzz', 'curly', 'bald', 'long', 'tail', 'ridge', 'bun', 'short', 'buzz']
const CURLS: Hair[] = ['buzz', 'buzz', 'short', 'short', 'curly', 'afro', 'bald', 'ridge', 'curly', 'tail', 'buzz', 'bun']

/** A number from 0 to 1 out of ``id``, a different one for each ``salt``: the same every time. */
export function chance(id: number, salt: number): number {
  let h = (Math.imul(id | 0, 0x9e3779b1) ^ Math.imul(salt + 1, 0x85ebca6b)) >>> 0
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d) >>> 0
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39) >>> 0
  return ((h ^ (h >>> 15)) >>> 0) / 4294967296
}

const pick = <T>(list: readonly T[], k: number): T => list[Math.min(list.length - 1, Math.floor(k * list.length))]

/** How player ``id`` looks. Keepers and centre-backs run tall, wingers small. */
export function lookOf(id: number, position = ''): Look {
  const role = position === 'GK' ? 0.035 : position === 'CB' ? 0.025 : /^(LW|RW|LM|RM|AM)$/.test(position) ? -0.02 : 0
  const t = (chance(id, 1) + chance(id, 2)) / 2
  const s = chance(id, 3)
  const skin = s < 0.3 ? 0 : s < 0.54 ? 1 : s < 0.66 ? 2 : s < 0.76 ? 3 : s < 0.88 ? 4 : 5
  const hair = pick(skin >= 3 ? CURLS : CROPS, chance(id, 4))
  const colour = skin >= 3 ? (chance(id, 5) < 0.94 ? pick(DARK, chance(id, 6)) : '#c9a05c') : pick(MIXED, Math.pow(chance(id, 5), 1.25))
  const b = chance(id, 7)
  return {
    tall: 0.95 + 0.1 * t + role,
    wide: 0.94 + 0.13 * chance(id, 8) + (position === 'CB' ? 0.03 : 0),
    skin,
    hair,
    hairColor: colour,
    beard: b < 0.6 ? 0 : b < 0.82 ? 1 : 2,
    headband: hair === 'long' && chance(id, 9) < 0.6,
    boots: pick(BOOTS, chance(id, 10)),
    sleeves: chance(id, 11) < 0.22,
    left: chance(id, 12) < 0.24,
    habit: Math.floor(chance(id, 13) * 100),
  }
}
