import { expect, test } from 'vitest'

import { ApiError } from './client'
import { asText, isOurs } from './problems'

test('only what broke in the pages is theirs to report', () => {
  expect(isOurs(new TypeError("undefined is not an object (evaluating 'x.y')"))).toBe(true)
  expect(isOurs('something odd')).toBe(true)
  expect(isOurs(new ApiError(500, 'the server keeps its own'))).toBe(false)
  expect(isOurs(new TypeError('Load failed'))).toBe(false)
  expect(isOurs(new DOMException('given up', 'AbortError'))).toBe(false)
  expect(isOurs(undefined)).toBe(false)
})

test('the text to send has everything about each', () => {
  const one = { at: '2026-12-25T21:00:00-05:00', version: '0.1280', doing: 'POST /api/career/advance', career: 'college, 2027-02-02', error: 'KeyError: 5', trace: ['world/season.py:10 after_day'], times: 3 }
  expect(asText([one, { ...one, times: 1, career: null }])).toBe(
    [
      '2026-12-25T21:00:00-05:00  v0.1280  (3 times)',
      'While: POST /api/career/advance',
      'Career: college, 2027-02-02',
      'KeyError: 5',
      '  world/season.py:10 after_day',
      '',
      '2026-12-25T21:00:00-05:00  v0.1280',
      'While: POST /api/career/advance',
      'KeyError: 5',
      '  world/season.py:10 after_day',
    ].join('\n'),
  )
})
