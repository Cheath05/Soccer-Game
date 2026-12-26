// What a moment of the match sounds like, feels like and says: a thump for a kick, a groan for a miss,
// SAVED over the keeper, the phone's tap for a goal. Pure: show.ts asks as the picture reaches each
// thing the engine recorded, then draws and plays the answer. The crowd is the home side's.

import { sideOf } from './acts'
import type { HapticKind } from './haptics'
import type { Action } from './protocol'

export type Sound = 'kick' | 'thud' | 'net' | 'whistle' | 'long' | 'cheer' | 'groan' | 'ooh' | 'clap'

export interface Pop {
  text: string
  size: 'small' | 'big' | 'goal'
  team: number // whose colours
  who: number // the player named with it, or -1
  card: 'yellow' | 'red' | null
  x: number // where, for a small one (pitch metres)
  y: number
  late: number // real seconds to wait first
}

export interface Cue {
  sounds: { sound: Sound; level: number; late: number }[]
  pop: Pop | null
  shake: number // 0-1
  haptic: HapticKind | null
  turf: number // bits of it thrown up, at (x, y)
  x: number
  y: number
}

type Shot = Action & { k: 'shot' }

/** The cue for action ``a``, or null for one nobody would notice. ``shot``: the last shot before it.
 * ``mine``: the side the player manages. */
export function cueOf(a: Action, shot: Shot | null, mine: number): Cue | null {
  const cue: Cue = { sounds: [], pop: null, shake: 0, haptic: null, turf: 0, x: a.x, y: a.y }
  const say = (sound: Sound, level: number, late = 0) => cue.sounds.push({ sound, level, late })
  const pop = (text: string, size: Pop['size'], team: number, more: Partial<Pop> = {}) => {
    cue.pop = { text, size, team, who: -1, card: null, x: a.x, y: a.y, late: 0, ...more }
  }
  switch (a.k) {
    case 'pass':
      if (a.headed) return null // the header has been heard
      say('kick', a.kind === 'throw' ? 0.06 : a.lofted ? 0.42 : 0.2)
      if (a.lofted && a.kind !== 'throw') cue.turf = 3
      return cue
    case 'shot':
      say('kick', a.header ? 0.3 : 0.8)
      cue.turf = a.header ? 0 : 6
      cue.haptic = sideOf(a.p) === mine || a.xg >= 0.15 ? 'light' : null
      return cue
    case 'header':
      say('kick', 0.18)
      return cue
    case 'save': {
      const xg = shot?.xg ?? 0
      const saver = sideOf(a.p)
      say('thud', 0.35)
      say(saver === 0 ? 'cheer' : 'ooh', Math.min(0.75, 0.3 + xg * 1.4), 0.1)
      if (a.how !== 'catch' || xg >= 0.08) pop(a.how === 'tip' ? 'TIPPED OVER' : xg >= 0.25 ? 'WHAT A SAVE' : 'SAVED', 'small', saver)
      cue.shake = a.how === 'tip' || xg >= 0.25 ? 0.25 : 0
      cue.haptic = 'medium'
      cue.turf = 5
      return cue
    }
    case 'block':
      // a pass that came off somebody: it happens all the time, so it's heard and no more
      if (a.how === 'pass') {
        say('thud', 0.26)
        return cue
      }
      say('thud', 0.4)
      say(sideOf(a.p) === 0 ? 'clap' : 'ooh', 0.3, 0.1)
      pop('BLOCKED', 'small', sideOf(a.p))
      cue.haptic = 'light'
      return cue
    case 'duel':
      if (a.outcome === 'beaten') return null
      if (a.smother && a.outcome === 'won') pop('SMOTHERED', 'small', sideOf(a.p))
      say('thud', a.slide ? 0.34 : 0.2)
      if (a.outcome === 'won' && a.slide && sideOf(a.p) === 0) say('clap', 0.25, 0.15)
      cue.turf = a.slide ? 14 : 4
      return cue
    case 'foul': {
      say('whistle', 1)
      const off = sideOf(Math.max(0, a.p))
      if (a.penalty) {
        say(off === 0 ? 'groan' : 'cheer', 0.8, 0.25)
        pop('PENALTY', 'big', 1 - off, { late: 0.25 })
        cue.shake = 0.3
        cue.haptic = 'heavy'
      } else if (a.card === 'yellow') {
        say(off === 0 ? 'groan' : 'clap', 0.35, 0.5)
        pop('YELLOW CARD', 'big', off, { who: a.p, card: 'yellow', late: 0.7 })
        cue.haptic = off === mine ? 'medium' : null
      } else if (a.card !== 'none') {
        say(off === 0 ? 'groan' : 'cheer', 0.85, 0.5)
        pop('RED CARD', 'big', off, { who: a.p, card: 'red', late: 0.7 })
        cue.shake = 0.35
        cue.haptic = 'heavy'
      }
      return cue
    }
    case 'offside':
      say('whistle', 0.8)
      pop('OFFSIDE', 'small', sideOf(Math.max(0, a.p)), { late: 0.15 })
      return cue
    case 'goal': {
      const home = a.team === 0
      say('net', 0.7)
      say(home ? 'cheer' : 'groan', 1, 0.12)
      if (!home) say('cheer', 0.22, 0.3) // the away end
      pop(a.own_goal ? 'OWN GOAL' : 'GOAL!', 'goal', a.team)
      cue.shake = 1
      cue.haptic = a.team === mine ? 'success' : 'warning'
      return cue
    }
    case 'pen': {
      if (a.winner >= 0) {
        say(a.winner === 0 ? 'cheer' : 'groan', 1, 0.1)
        if (a.winner !== 0) say('cheer', 0.3, 0.3)
        say('long', 0.8, 1.6)
        pop(a.winner === mine ? 'WE WIN IT!' : 'IT\'S OVER', 'goal', a.winner, { late: 0.35 })
        cue.shake = 1
        cue.haptic = a.winner === mine ? 'success' : 'warning'
      } else if (a.scored) {
        say(sideOf(a.p) === 0 ? 'cheer' : 'groan', 0.6, 0.1)
        pop('SCORED', 'small', sideOf(a.p))
        cue.haptic = 'medium'
      }
      if (a.scored) say('net', 0.7)
      return cue
    }
    case 'taken':
      if (a.kind === 'kickoff') {
        say('whistle', 0.8)
        return cue
      }
      return null
    case 'restart':
      if (a.kind !== 'corner' || a.team !== 0) return null
      say('clap', 0.3, 0.3)
      return cue
    case 'period':
      say('long', 1)
      return cue
    case 'claim':
      say('thud', 0.2)
      return cue
    case 'lunge':
      if (!a.slide) return null
      say('thud', 0.2)
      cue.turf = 5
      return cue
    default:
      return null
  }
}

/** What whoever's playing ``me`` feels in the controller as ``a`` happens, given what the side would
 * (``side``): his own touches, tackles and knocks. The rest of the match only if it's a goal or a card. */
export function feelOf(a: Action, side: HapticKind | null, me: number): HapticKind | null {
  switch (a.k) {
    case 'goal':
    case 'pen':
      return side
    case 'foul':
      return a.p === me || a.o === me ? 'heavy' : a.card === 'none' ? null : side
    case 'duel':
      // his foot in, or somebody's on him
      return a.p !== me && a.o !== me ? null : a.outcome === 'beaten' ? 'light' : 'medium'
    case 'shot':
      return a.p === me ? 'medium' : null
    case 'pass':
    case 'header':
    case 'receive':
    case 'block':
    case 'skill':
      return a.p === me ? 'light' : null
    case 'lunge':
      return a.p === me && a.slide ? 'medium' : null
    default:
      return null
  }
}

/** The cue for a shot that has gone past the goal, once it's seen to. */
export function missOf(shot: Shot): Cue {
  const [y, z] = shot.aim
  const big = shot.xg >= 0.1
  const over = z > 2.44 && Math.abs(y - 34) < 4.6
  return {
    sounds: [{ sound: sideOf(shot.p) === 0 ? 'ooh' : 'clap', level: Math.min(0.8, 0.25 + shot.xg * 1.8), late: 0 }],
    pop: big ? { text: over ? 'OVER THE BAR' : 'WIDE', size: 'small', team: sideOf(shot.p), who: -1, card: null, x: shot.x > 52.5 ? 105 : 0, y, late: 0 } : null,
    shake: 0,
    haptic: null,
    turf: 0,
    x: shot.x,
    y: shot.y,
  }
}
