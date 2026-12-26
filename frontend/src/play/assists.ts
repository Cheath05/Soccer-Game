// How much he's helped with each thing (backend own_man.yaml `assists`), as this device likes it.
import { keep, recall } from '../lib/remembered'

export type Much = 'assisted' | 'semi' | 'manual'
export interface Assists {
  passing: Much
  shooting: Much
  defending: Exclude<Much, 'semi'>
}

const USUAL: Assists = { passing: 'assisted', shooting: 'assisted', defending: 'assisted' }
export const HOW: Record<Much, string> = { assisted: 'Assisted', semi: 'Semi', manual: 'Manual' }
export const ASSISTS: { what: keyof Assists; label: string; choices: Much[]; says: Partial<Record<Much, string>> }[] = [
  {
    what: 'passing',
    label: 'Passing',
    choices: ['assisted', 'semi', 'manual'],
    says: {
      assisted: 'Finds the best man near where you point, and plays it round or over whoever’s in the way.',
      semi: 'Goes to the man you point at, however well he’s marked.',
      manual: 'Goes exactly where you point, as far as you hold it.',
    },
  },
  {
    what: 'shooting',
    label: 'Shooting',
    choices: ['assisted', 'semi', 'manual'],
    says: {
      assisted: 'Picks the best opening on the side you point to. Holding too long won’t send it over the bar.',
      semi: 'Goes for the corner you point to. Hold too long and it goes over.',
      manual: 'Goes exactly where you point, wide or over included.',
    },
  },
  {
    what: 'defending',
    label: 'Defending',
    choices: ['assisted', 'manual'],
    says: {
      assisted: 'Steps in to reach a tackle, and L2 on its own keeps you between your man and the goal.',
      manual: 'Tackles and positioning are all yours.',
    },
  },
]

/** What's wanted on this device, with the usual for anything that isn't said or makes no sense. */
export function assists(): Assists {
  const kept = recall<Partial<Record<keyof Assists, unknown>>>('play-assists', 'device') ?? {}
  const own = Object.fromEntries(ASSISTS.map(({ what, choices }) => [what, choices.find((c) => c === kept[what]) ?? USUAL[what]]))
  return own as unknown as Assists
}

export const keepAssists = (to: Assists) => keep('play-assists', 'device', to)
