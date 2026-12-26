// The controller's buttons, as they look on it, and what each is for: FC 27's own layout.
import { Table } from '@mantine/core'
import type { ReactNode } from 'react'

import type { OwnInfo } from '../match-viewer/protocol'

const SHAPES = {
  cross: ['#8fb4ff', 'M7.500 7.500l9 9M16.500 7.500l-9 9', 'Cross'],
  circle: ['#ff7f86', 'M12 6.800a5.200 5.200 0 1 0 0 10.400a5.200 5.200 0 1 0 0-10.400', 'Circle'],
  square: ['#f2a0dc', 'M7.300 7.300h9.400v9.400H7.300z', 'Square'],
  triangle: ['#6fe0b4', 'M12 6.300l5.600 9.700H6.400z', 'Triangle'],
} as const
export type Shape = keyof typeof SHAPES
const KEYS: Record<string, string> = { cross: 'K', circle: 'L', square: 'J', triangle: 'I', L1: 'U', R1: 'O', L2: 'H', R2: 'Shift', 'Left stick': 'WASD', 'Right stick': 'P', Options: 'Esc' }

/** One of them. ``keys``: the keyboard's key for it instead. */
export function Key({ name, keys }: { name: string; keys: boolean }) {
  const shape = SHAPES[name as Shape]
  if (keys || !shape) return <kbd className="fs-pad-key">{keys ? KEYS[name] : name}</kbd>
  const [colour, path, label] = shape
  return (
    <svg className="fs-pad-shape" viewBox="0 0 24 24" role="img" aria-label={label}>
      <circle cx="12" cy="12" r="11.500" fill="#10151c" />
      <path d={path} fill="none" stroke={colour} strokeWidth="2.200" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

type Row = [names: string[], what: string]
const ON_THE_BALL: Row[] = [
  [['cross'], 'Pass. Hold it for one further off'],
  [['R1', 'cross'], 'Driven pass'],
  [['triangle'], 'Through ball'],
  [['L1', 'triangle'], 'Lobbed through ball'],
  [['square'], 'Lob or cross'],
  [['circle'], 'Shoot. A tap stays low; hold it for harder and higher'],
  [['R1', 'circle'], 'Finesse shot'],
  [['L1', 'circle'], 'Chip'],
  [['L1', 'R1', 'circle'], 'Power shot'],
  [['Right stick'], 'Skill move'],
  [['L2'], 'Shield the ball'],
]
const OURS: Row[] = [
  [['cross'], 'Call for a pass'],
  [['triangle'], 'Call for one in behind'],
  [['square'], 'Call for a cross'],
  [['circle'], 'Tell him to shoot'],
  [['L1'], 'Hold: take up your position'],
]
const THEIRS: Row[] = [
  [['cross'], 'Hold: close him down'],
  [['circle'], 'Standing tackle'],
  [['square'], 'Sliding tackle'],
  [['L2'], 'Hold: jockey. On its own, stay goal-side of him'],
  [['R1'], 'Hold: a team-mate goes to the ball'],
  [['L1'], 'Hold: take up your position'],
]
const ALWAYS: Row[] = [
  [['Left stick'], 'Move'],
  [['R2'], 'Sprint'],
  [['Options'], 'Pause'],
]

const press = (names: string[], keys: boolean): ReactNode => (
  <span className="fs-pad-press">
    {names.map((name) => (
      <Key key={name} name={name} keys={keys} />
    ))}
  </span>
)

/** All of them. */
export function ButtonGuide({ keys }: { keys: boolean }) {
  const parts: [string, Row[]][] = [['Always', ALWAYS], ['You have the ball', ON_THE_BALL], ['A team-mate has it', OURS], ['They have it', THEIRS]]
  return (
    <div className="fs-pad-guide">
      {parts.map(([title, rows]) => (
        <section key={title}>
          <h4 className="fs-label">{title}</h4>
          <Table verticalSpacing={4} horizontalSpacing={6} withRowBorders={false}>
            <Table.Tbody>
              {rows.map(([names, what]) => (
                <Table.Tr key={what}>
                  <Table.Td w={96}>{press(names, keys)}</Table.Td>
                  <Table.Td fz="sm">{what}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </section>
      ))}
    </div>
  )
}

const SHORT: Record<'mine' | 'ours' | 'theirs', Row[]> = {
  mine: [[['cross'], 'Pass'], [['triangle'], 'Through'], [['square'], 'Cross'], [['circle'], 'Shoot']],
  ours: [[['cross'], 'Call for it'], [['triangle'], 'In behind'], [['square'], 'Cross it'], [['circle'], 'Shoot!']],
  theirs: [[['cross'], 'Close down'], [['square'], 'Slide'], [['circle'], 'Tackle']],
}

/** What the four buttons do as things stand, in the corner of the picture. */
export function Hints({ own, keys }: { own: OwnInfo; keys: boolean }) {
  return (
    <div className="fs-play-hints" aria-hidden="true">
      {SHORT[own.has_it ? 'mine' : own.ours ? 'ours' : 'theirs'].map(([names, what]) => (
        <span key={what}>
          {press(names, keys)} {what}
        </span>
      ))}
    </div>
  )
}
