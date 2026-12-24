import type { Career } from '../api/types'
import type { CareerKind } from './nav'

/** Which of the three careers this is: a professional club's manager (who may manage a country as
 * well), a college coach, or a national team's manager without a club. */
export function careerKind(career: Career): CareerKind {
  return career.nation_only ? 'nation' : career.college ? 'college' : 'club'
}
