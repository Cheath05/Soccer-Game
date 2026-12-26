import { beforeEach, expect, it, vi } from 'vitest'

import { assists, keepAssists } from './assists'

beforeEach(() => {
  const kept = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v) })
})

it('are all on until somebody says otherwise, and are remembered', () => {
  expect(assists()).toEqual({ passing: 'assisted', shooting: 'assisted', defending: 'assisted' })
  keepAssists({ passing: 'manual', shooting: 'semi', defending: 'manual' })
  expect(assists()).toEqual({ passing: 'manual', shooting: 'semi', defending: 'manual' })
})

it("take no notice of what isn't one of them", () => {
  keepAssists({ passing: 'magic', shooting: 'semi', defending: 'semi' } as never)
  expect(assists()).toEqual({ passing: 'assisted', shooting: 'semi', defending: 'assisted' })
})
