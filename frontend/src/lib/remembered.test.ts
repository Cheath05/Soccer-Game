import { beforeEach, expect, test, vi } from 'vitest'

import { keep, recall } from './remembered'

const fakeStorage = () => {
  const kept = new Map<string, string>()
  return { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => kept.set(k, v), removeItem: (k: string) => kept.delete(k) }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', fakeStorage())
  vi.stubGlobal('sessionStorage', fakeStorage())
})

test('a list comes back as it was left, and is forgotten when cleared', () => {
  keep('squad.sort', 'device', { key: 'age', desc: true })
  expect(recall('squad.sort', 'device')).toEqual({ key: 'age', desc: true })
  expect(recall('squad.sort', 'visit')).toBeUndefined()
  keep('squad.sort', 'device', null)
  expect(recall('squad.sort', 'device')).toBeUndefined()
})

test('what it can’t read counts as nothing', () => {
  localStorage.setItem('footsim.last.squad.sort', '{oops')
  expect(recall('squad.sort', 'device')).toBeUndefined()
  vi.stubGlobal('localStorage', undefined)
  expect(recall('squad.sort', 'device')).toBeUndefined()
  expect(() => keep('squad.sort', 'device', 1)).not.toThrow()
})
