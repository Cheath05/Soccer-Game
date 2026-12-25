import { Drawer, Stack } from '@mantine/core'
import type { ReactNode } from 'react'

import type { ShownGroup, ShownItem, ShownPage } from '../lib/nav'
import { ICONS } from './NavIcons'

// The phone's navigation: the career's four most used pages and More at the thumb, and a sheet
// with the rest of its menu, in the same groups as the computer's (lib/nav.ts).

export function TabBar({ items, moreActive, onPick, onMore }: {
  items: ShownItem[]
  moreActive: boolean
  onPick: (page: ShownPage) => void
  onMore: () => void
}) {
  return (
    <nav className="fs-tabbar" aria-label="Main">
      {items.map((item) => (
        <button
          key={item.label}
          type="button"
          className="fs-tab"
          data-active={item.active || undefined}
          aria-current={item.active ? 'page' : undefined}
          onClick={() => onPick(item)}
        >
          {ICONS[item.icon]}
          {item.label}
        </button>
      ))}
      <button type="button" className="fs-tab" data-active={moreActive || undefined} aria-haspopup="dialog" onClick={onMore}>
        {ICONS.more}
        More
      </button>
    </nav>
  )
}

function Entry({ item, onPick }: { item: ShownItem; onPick: (page: ShownPage) => void }) {
  if (item.pages.length === 0) {
    return (
      <button type="button" className="fs-more-item" data-active={item.active || undefined} aria-current={item.active ? 'page' : undefined} onClick={() => onPick(item)}>
        {ICONS[item.icon]}
        {item.label}
      </button>
    )
  }
  // An entry of several pages: each is a tap away.
  return (
    <div className="fs-more-section" role="group" aria-label={item.label} data-active={item.active || undefined}>
      <span className="fs-more-title">
        {ICONS[item.icon]}
        {item.label}
      </span>
      <div className="fs-more-pages">
        {item.pages.map((page) => (
          <button key={page.label} type="button" className="fs-more-page" data-active={page.active || undefined} aria-current={page.active ? 'page' : undefined} onClick={() => onPick(page)}>
            {page.label}
          </button>
        ))}
      </div>
    </div>
  )
}

// The sheet opens with this chosen; otherwise the search in it is, and its list opens before it's there.
const CLOSE = { 'aria-label': 'Close', size: 44, 'data-autofocus': true }

export function MoreSheet({ opened, onClose, title, groups, onPick, header, footer }: {
  opened: boolean
  onClose: () => void
  title: string
  groups: ShownGroup[]
  onPick: (page: ShownPage) => void
  header?: ReactNode
  footer?: ReactNode
}) {
  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      size="auto"
      title={title}
      radius="lg"
      closeButtonProps={CLOSE}
      styles={{
        inner: { alignItems: 'flex-end' },
        content: { height: 'auto', maxHeight: '88dvh', borderBottomLeftRadius: 0, borderBottomRightRadius: 0, background: 'var(--fs-surface)' },
        header: { background: 'var(--fs-surface)' },
        title: { fontFamily: 'var(--fs-heading)', fontWeight: 700, fontSize: '1.4rem', textTransform: 'uppercase' },
        body: { paddingBottom: 'calc(16px + env(safe-area-inset-bottom))' },
      }}
    >
      <Stack gap="md">
        {header}
        {groups.map((group) => (
          <section key={group.label ?? ''} aria-label={group.label ?? undefined}>
            {group.label && <span className="fs-label">{group.label}</span>}
            <div className="fs-more-grid">
              {group.items.map((item) => (
                <Entry key={item.label} item={item} onPick={onPick} />
              ))}
            </div>
          </section>
        ))}
        {footer}
      </Stack>
    </Drawer>
  )
}
