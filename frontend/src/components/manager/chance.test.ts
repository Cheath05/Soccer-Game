import { expect, test } from 'vitest'

import { chanceLabel } from './chance'

test('a better chance never reads worse', () => {
  const order = ['Out of reach', 'Long shot', 'Fair chance', 'Strong chance']
  const seen = [0, 0.05, 0.1, 0.29, 0.3, 0.59, 0.6, 1].map((c) => order.indexOf(chanceLabel(c).label))
  expect(seen).toEqual([...seen].sort((a, b) => a - b))
  expect(new Set(seen).size).toBe(4)
})
