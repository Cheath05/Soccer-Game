import type { ReactNode } from 'react'

// The menu's icons (lib/nav.ts names them), drawn as lines on a 24-unit square.

const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' } as const
const icon = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" aria-hidden="true" {...stroke}>
    {children}
  </svg>
)

export const ICONS = {
  home: icon(<><path d="M4 11.5 12 4l8 7.5" /><path d="M6.5 10v9h11v-9" /><path d="M10 19v-5h4v5" /></>),
  squad: icon(<><circle cx="9" cy="8" r="3.2" /><path d="M3 19c.6-3.4 3-5 6-5s5.4 1.6 6 5" /><circle cx="17" cy="9" r="2.4" /><path d="M16.5 14.2c2.4.2 4 1.7 4.5 4.3" /></>),
  tactics: icon(<><rect x="3.5" y="4" width="17" height="16" rx="2" /><path d="M12 4v16" /><circle cx="12" cy="12" r="2.6" /><path d="M3.5 9.5h3v5h-3M20.5 9.5h-3v5h3" /></>),
  transfers: icon(<><path d="M4 8.5h13" /><path d="m14 5 3.5 3.5L14 12" /><path d="M20 15.5H7" /><path d="m10 12-3.5 3.5L10 19" /></>),
  more: icon(<><circle cx="5.5" cy="12" r="1.3" /><circle cx="12" cy="12" r="1.3" /><circle cx="18.5" cy="12" r="1.3" /></>),
  finances: icon(<><rect x="3.5" y="6" width="17" height="12" rx="2" /><circle cx="12" cy="12" r="2.5" /><path d="M7 9.5v5M17 9.5v5" /></>),
  calendar: icon(<><rect x="4" y="5.5" width="16" height="14.5" rx="2" /><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4" /></>),
  fixtures: icon(<><path d="M5 6.5h14M5 12h14M5 17.5h9" /></>),
  league: icon(<><path d="M5 20V10M12 20V4M19 20v-7" /></>),
  cups: icon(<><path d="M8 4h8v5a4 4 0 0 1-8 0z" /><path d="M8 6H5c0 3 1.5 4.5 3.5 4.5M16 6h3c0 3-1.5 4.5-3.5 4.5" /><path d="M12 13v4M8.5 20h7M9.5 17h5" /></>),
  europe: icon(<><circle cx="12" cy="12" r="8" /><path d="M4 12h16M12 4c2.5 2.5 2.5 13.5 0 16M12 4c-2.5 2.5-2.5 13.5 0 16" /></>),
  club: icon(<><path d="M12 3.5 19 6v5.5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z" /><path d="M9.5 12 11.5 14l3.5-4" /></>),
  saves: icon(<><path d="M5 4.5h11l3 3V19.5H5z" /><path d="M8 4.5v5h7v-5M8 19.5v-6h8v6" /></>),
  roster: icon(<><rect x="5" y="4.5" width="14" height="16" rx="2" /><path d="M9 4.5V3h6v1.5" /><path d="M8.5 10h7M8.5 13.5h7M8.5 17h4" /></>),
  college: icon(<><path d="m3 9.5 9-4.5 9 4.5-9 4.5z" /><path d="M7 11.5V16c1.5 1.5 3 2 5 2s3.5-.5 5-2v-4.5" /><path d="M21 9.5V14" /></>),
  recruiting: icon(<><circle cx="10" cy="8" r="3.2" /><path d="M4 19c.6-3.4 3-5 6-5 1.6 0 3 .5 4 1.3" /><path d="M18 13v6M15 16h6" /></>),
  search: icon(<><circle cx="10.5" cy="10.5" r="6" /><path d="m15 15 5 5" /></>),
  settings: icon(<><path d="M4 7h10M18 7h2M4 12h4M12 12h8M4 17h12M20 17h0" /><circle cx="16" cy="7" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="17" r="2" /></>),
  matchday: icon(<><circle cx="12" cy="12" r="8" /><path d="m12 8 3.2 2.3-1.2 3.7h-4l-1.2-3.7z" /></>),
  career: icon(<><rect x="3.5" y="7.5" width="17" height="12" rx="2" /><path d="M9 7.5V5.5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3.5 12.5h17M12 11.5v2" /></>),
  rankings: icon(<><path d="M10 6h10M10 12h10M10 18h10" /><path d="m4 5 1.5-1v5M4 15.5c2-1.5 3 .5 1.5 2L4 20h3" /></>),
  help: icon(<><circle cx="12" cy="12" r="8.5" /><path d="M9.7 9.5a2.4 2.4 0 1 1 3.4 2.2c-.8.4-1.1.9-1.1 1.8" /><path d="M12 16.7v.1" /></>),
  program: icon(<><path d="M4 20h16M5.5 20V10.5M18.5 20V10.5M3.5 10.5 12 5l8.5 5.5z" /><path d="M10 20v-5h4v5" /></>),
} as const

export type NavIcon = keyof typeof ICONS
