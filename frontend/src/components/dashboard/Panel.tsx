import { Card, Text } from '@mantine/core'
import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

/** A card on Home: its heading opens the page with the rest of it. */
export default function Panel({ title, to, search, right, children }: { title: string; to: string; search?: Record<string, string>; right?: ReactNode; children: ReactNode }) {
  return (
    <Card component="section" aria-label={title} withBorder h="100%" padding="md">
      <div className="fs-panel-head">
        <Link to={to as never} search={(search ?? {}) as never} className="fs-panel-link">
          <h2>{title}</h2>
          <span aria-hidden>›</span>
        </Link>
        {right}
      </div>
      {children}
    </Card>
  )
}

/** Lines of a label and its figure. */
export function Figures({ rows }: { rows: { label: string; value: ReactNode; color?: string }[] }) {
  return (
    <dl className="fs-figures">
      {rows.map((r) => (
        <div key={r.label}>
          <dt>{r.label}</dt>
          <Text component="dd" m={0} className="fs-num" fz={20} lh={1.2} c={r.color}>
            {r.value}
          </Text>
        </div>
      ))}
    </dl>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <Text size="sm" c="dimmed" py="xs">
      {children}
    </Text>
  )
}
