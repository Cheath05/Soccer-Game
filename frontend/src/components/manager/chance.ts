// How likely a club is to take him, in words: the number behind it is only an estimate.
export function chanceLabel(chance: number): { label: string; color: string } {
  if (chance >= 0.6) return { label: 'Strong chance', color: 'teal' }
  if (chance >= 0.3) return { label: 'Fair chance', color: 'blue' }
  if (chance >= 0.1) return { label: 'Long shot', color: 'orange' }
  return { label: 'Out of reach', color: 'gray' }
}
