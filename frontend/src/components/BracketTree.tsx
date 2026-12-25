import { Button, Group, SegmentedControl, Stack, Text } from '@mantine/core'
import { useElementSize } from '@mantine/hooks'
import { useNavigate } from '@tanstack/react-router'
import { type CSSProperties, type ReactNode, useMemo, useState } from 'react'

import { useCareer } from '../api/hooks'
import { place, type Placed, type Tree, type TreeNode, type TreeSide } from '../lib/bracket'

// A whole tournament at a glance (lib/bracket.ts): every match from the first round to the final,
// with a dotted line from each to the one its winner goes to. It opens fitted to the screen: the
// two halves of the draw meeting in the middle where there's room, or else left to right.

const WIDE = 118 // a match, before any scaling, in pixels
const HIGH = 56
const GAP = 22
const ROW = 64
const HEAD = 34
const SMALLEST = 0.45 // smaller than this can't be read: then it scrolls sideways

const across = (columns: number) => columns * WIDE + (columns - 1) * GAP

export default function BracketTree({ tree, byRound, onOpen, open }: { tree: Tree; byRound?: ReactNode; onOpen?: (id: string) => void; open?: string | null }) {
  const [view, setView] = useState('bracket')
  const [large, setLarge] = useState(false)
  const { ref, width } = useElementSize()
  const rounds = tree.rounds.length
  // Two halves, unless that would make it much smaller than one direction would be.
  const halves = width === 0 || width / across(2 * rounds - 1) >= 0.68
  const placed = useMemo(() => place(tree, halves), [tree, halves])
  const natural = across(placed.columns.length)
  const fitted = width ? Math.min(1, Math.max(SMALLEST, width / natural)) : 1
  const scale = large ? 1 : fitted
  return (
    <Stack gap="xs">
      <Group gap="xs" justify="space-between">
        {byRound !== undefined ? (
          <SegmentedControl
            size="xs"
            aria-label="Show the tournament"
            value={view}
            onChange={setView}
            data={[
              { value: 'bracket', label: 'Whole bracket' },
              { value: 'rounds', label: 'Round by round' },
            ]}
          />
        ) : (
          <span />
        )}
        {view === 'bracket' && fitted < 0.98 && (
          <Button size="compact-sm" variant="default" onClick={() => setLarge(!large)}>
            {large ? 'Fit to screen' : 'Larger'}
          </Button>
        )}
      </Group>
      <div ref={ref} className="fs-tree-box" hidden={view !== 'bracket'}>
        {width > 0 && <Drawing tree={tree} placed={placed} width={Math.max(natural, width / scale)} scale={scale} onOpen={onOpen} open={open} />}
      </div>
      {view !== 'bracket' && byRound}
    </Stack>
  )
}

function Drawing({ tree, placed, width, scale, onOpen, open }: { tree: Tree; placed: Placed; width: number; scale: number; onOpen?: (id: string) => void; open?: string | null }) {
  const userId = useCareer().data?.club.id
  const navigate = useNavigate()
  const columns = placed.columns.length
  const wide = Math.min(200, (width - (columns - 1) * GAP) / columns)
  const step = columns > 1 ? (width - wide) / (columns - 1) : 0
  const left = (column: number) => column * step
  const middle = (y: number) => HEAD + y * ROW + ROW / 2
  const height = HEAD + placed.rows * ROW
  const mine = (n: TreeNode) => userId !== undefined && (n.a.club?.id === userId || n.b.club?.id === userId)
  const click = (n: TreeNode) => (onOpen ? () => onOpen(n.id) : n.fixture !== null ? () => void navigate({ to: '/match/$fixtureId', params: { fixtureId: String(n.fixture) } }) : undefined)
  return (
    <div className="fs-tree" style={{ width, height, zoom: scale } as CSSProperties}>
      {placed.columns.map(({ round }, column) => (
        <div key={column} className="fs-tree-head" style={{ left: left(column), width: wide }}>
          <b>{tree.rounds[round].name}</b>
          {tree.rounds[round].when && <span>{tree.rounds[round].when}</span>}
        </div>
      ))}
      <svg width={width} height={height} aria-hidden>
        {placed.lines.map(({ from, to, slot }) => {
          const back = from.column > to.column // the right half runs inwards
          const x1 = back ? left(from.column) : left(from.column) + wide
          const x2 = back ? left(to.column) + wide : left(to.column)
          const y1 = middle(from.y)
          const y2 = middle(to.y) + (slot === 'a' ? -10 : 8)
          const bend = back ? x2 + (left(to.column + 1) - x2) / 2 : x2 - (x2 - (left(to.column - 1) + wide)) / 2
          const won = from.node.winner
          const ours = userId !== undefined && won !== null && from.node[won].club?.id === userId
          return <path key={`${from.node.id}-${to.node.id}-${slot}`} d={`M${x1} ${y1}H${bend}V${y2}H${x2}`} data-won={won !== null || undefined} data-mine={ours || undefined} />
        })}
      </svg>
      {placed.spots.map(({ node, column, y, side }) => {
        const go = click(node)
        return (
          <div
            key={node.id}
            className="fs-tree-match"
            style={{ left: left(column), width: wide, top: middle(y) - HIGH / 2, height: HIGH }}
            data-side={side}
            data-mine={mine(node) || undefined}
            data-open={open === node.id || undefined}
            role={go ? 'button' : undefined}
            tabIndex={go ? 0 : undefined}
            aria-label={`${tree.rounds[node.round].name}: ${node.a.label} v ${node.b.label}`}
            onClick={go}
            onKeyDown={go ? (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), go()) : undefined}
          >
            <Side side={node.a} won={node.winner === 'a'} lost={node.winner === 'b'} />
            <Side side={node.b} won={node.winner === 'b'} lost={node.winner === 'a'} />
            <small>{node.note}</small>
          </div>
        )
      })}
    </div>
  )
}

function Side({ side, won, lost }: { side: TreeSide; won: boolean; lost: boolean }) {
  return (
    <div className="fs-tree-side" data-won={won || undefined} data-lost={lost || undefined} data-open={!side.club || undefined}>
      {side.seed != null && <i>{side.seed}</i>}
      <Text span inherit truncate title={side.label}>
        {/* where he comes from, the line shows */}
        {side.club ? side.label : side.label.replace(/^Winner of .*/, 'To be decided')}
      </Text>
      {side.goals != null && (
        <b>
          {side.goals}
          {side.pens != null && <sup>{side.pens}</sup>}
        </b>
      )}
    </div>
  )
}
