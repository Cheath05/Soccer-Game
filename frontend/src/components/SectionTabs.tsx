import { Link } from '@tanstack/react-router'
import { useEffect, useRef } from 'react'

import type { ShownItem } from '../lib/nav'

/** The tabs of a menu entry that holds several pages (Competitions: League, Cups, Europe…), above
 * the page. They're links: each page keeps its own address. */
export default function SectionTabs({ item }: { item: ShownItem }) {
  const list = useRef<HTMLElement>(null)
  const active = item.pages.find((p) => p.active)?.label
  // On a phone the row scrolls sideways: keep the page you're on in sight.
  useEffect(() => {
    const row = list.current
    const tab = row?.querySelector<HTMLElement>('[aria-current]')
    if (row && tab) row.scrollLeft = tab.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2
  }, [active])
  return (
    <nav className="fs-sections" aria-label={item.label} ref={list}>
      {item.pages.map((page) => (
        <Link
          key={page.label}
          to={page.to as never}
          // Tabs of one route keep what else is picked there (a division, say); another starts afresh.
          search={(item.to === page.to && page.search ? (prev: Record<string, unknown>) => ({ ...prev, ...page.search }) : (page.search ?? {})) as never}
          className="fs-section-tab"
          data-active={page.active || undefined}
          aria-current={page.active ? 'page' : undefined}
        >
          {page.label}
        </Link>
      ))}
    </nav>
  )
}
