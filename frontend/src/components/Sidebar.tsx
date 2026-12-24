import { AppShell, ScrollArea } from '@mantine/core'
import { Link, useRouterState } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { type NavMenu, type ShownGroup, type ShownPage, UTILITIES } from '../lib/nav'
import { AccountFooter } from './AuthGate'
import { ICONS, type NavIcon } from './NavIcons'
import VersionTag from './VersionTag'

function Entry({ page, icon, quiet = false }: { page: ShownPage; icon: NavIcon; quiet?: boolean }) {
  return (
    <Link to={page.to as never} search={(page.search ?? {}) as never} className="fs-nav" data-quiet={quiet || undefined} data-active={page.active || undefined} aria-current={page.active ? 'page' : undefined}>
      {ICONS[icon]}
      {page.label}
    </Link>
  )
}

/** The computer's menu: which career this is, its groups of pages, and the settings, saves and
 * help at the foot. */
export default function Sidebar({ menu, groups, top }: { menu: NavMenu; groups: ShownGroup[]; top?: ReactNode }) {
  const path = useRouterState({ select: (s) => s.location.pathname })
  return (
    <>
      <AppShell.Section>
        <div className="fs-career">
          {ICONS[menu.icon]}
          {menu.title}
        </div>
        {top}
      </AppShell.Section>
      <AppShell.Section grow component={ScrollArea} type="auto" scrollbarSize={6}>
        <nav aria-label="Main">
          {groups.map((group) => (
            <div key={group.label ?? ''} role="group" aria-label={group.label ?? undefined} className="fs-nav-group">
              {group.label && <span className="fs-label">{group.label}</span>}
              {group.items.map((item) => (
                <Entry key={item.label} page={item} icon={item.icon} />
              ))}
            </div>
          ))}
        </nav>
      </AppShell.Section>
      <AppShell.Section component="nav" aria-label="Settings and help" className="fs-nav-foot">
        {UTILITIES.map((u) => (
          <Entry key={u.to} page={{ to: u.to, search: undefined, label: u.label, active: path === u.to }} icon={u.icon} quiet />
        ))}
        <VersionTag
          help={(open) => (
            <button type="button" className="fs-nav" data-quiet aria-haspopup="dialog" onClick={open}>
              {ICONS.help}
              Help
            </button>
          )}
        />
        <AccountFooter />
      </AppShell.Section>
    </>
  )
}
