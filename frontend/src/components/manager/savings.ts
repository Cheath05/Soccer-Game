import type { Manager } from '../../api/manager'

const SAME = 0.05 // within this share of what he earns, a job pays about the same

/** Whether a job pays more than the one he has (1), less (-1) or about the same (0). Null without a club's
 * pay to hold it against. */
export function payAgainst(pay: number, now: number): 1 | 0 | -1 | null {
  if (now <= 0) return null
  return Math.abs(pay - now) < now * SAME ? 0 : pay > now ? 1 : -1
}

/** Pay days until he can afford something that costs this much, or null if he isn't paid. */
export function payDaysTo(me: Pick<Manager, 'savings_eur' | 'salary_eur' | 'nation_salary_eur'>, cost: number): number | null {
  const month = (me.salary_eur + me.nation_salary_eur) / 12
  return month > 0 ? Math.max(0, Math.ceil((cost - me.savings_eur) / month)) : null
}
