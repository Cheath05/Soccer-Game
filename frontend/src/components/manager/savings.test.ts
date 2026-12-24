import { describe, expect, it } from 'vitest'

import { payAgainst, payDaysTo } from './savings'

describe('saving up for a course', () => {
  const me = { savings_eur: 5000, salary_eur: 24000, nation_salary_eur: 0 }
  it('counts the pay days it takes', () => {
    expect(payDaysTo(me, 5000)).toBe(0)
    expect(payDaysTo(me, 9000)).toBe(2)
    expect(payDaysTo(me, 9001)).toBe(3)
    expect(payDaysTo({ ...me, nation_salary_eur: 24000 }, 9001)).toBe(2)
  })
  it('holds a job’s pay against his own', () => {
    expect([1300, 1020, 700].map((pay) => payAgainst(pay, 1000))).toEqual([1, 0, -1])
    expect(payAgainst(1000, 0)).toBeNull()
  })
  it('has no answer without pay', () => expect(payDaysTo({ ...me, salary_eur: 0 }, 9000)).toBeNull())
})
