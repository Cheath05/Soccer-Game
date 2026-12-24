import { Text } from '@mantine/core'
import type { ReactNode } from 'react'

/** An explanation for whoever wants it: a short label that opens it. */
export default function Details({ label, children, size = 'sm' }: { label: string; children: ReactNode; size?: string }) {
  return (
    <details className="fs-details">
      <summary>{label}</summary>
      <Text size={size} c="dimmed" component="div">
        {children}
      </Text>
    </details>
  )
}
