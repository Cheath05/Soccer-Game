import { beforeEach, expect, test } from 'vitest'

import type { TacticsUpdate } from '../api/types'
import { forgetTactics, lastTactics, rememberTactics, takeBackTactics } from './tacticsUndo'

const tactic = (formation: string): TacticsUpdate => ({ formation, roles: {}, lineup: null, instructions: {} })

beforeEach(() => forgetTactics())

test('undo goes back one change at a time, for each team on its own', () => {
  rememberTactics('club', tactic('4-4-2'))
  rememberTactics('club', tactic('4-3-3'))
  rememberTactics('nation', tactic('3-5-2'))
  expect(lastTactics('club')?.formation).toBe('4-3-3')
  takeBackTactics('club')
  expect(lastTactics('club')?.formation).toBe('4-4-2')
  takeBackTactics('club')
  expect(lastTactics('club')).toBeUndefined()
  expect(lastTactics('nation')?.formation).toBe('3-5-2')
})

test('a change that was refused leaves nothing to undo', () => {
  rememberTactics('club', tactic('4-4-2'))
  const before = rememberTactics('club', tactic('4-3-3'))
  forgetTactics('club', before)
  expect(lastTactics('club')?.formation).toBe('4-4-2')
})

test('only the last twenty are kept', () => {
  for (let n = 0; n < 30; n++) rememberTactics('club', tactic(`${n}`))
  for (let n = 0; n < 19; n++) takeBackTactics('club')
  expect(lastTactics('club')?.formation).toBe('10')
  takeBackTactics('club')
  expect(lastTactics('club')).toBeUndefined()
})
