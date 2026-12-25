import { useEffect, useRef } from 'react'

// Keys for a computer or a tablet with a keyboard. A key belongs to the page only when nobody is
// typing and no window or menu is open over it.

/** Whether this key press is the page's to use. */
export function free(event: KeyboardEvent): boolean {
  const target = event.target as HTMLElement | null
  if (event.defaultPrevented || event.repeat) return false
  if (target?.matches('input:not([type="radio"]), textarea, select, [contenteditable="true"]')) return false
  if (event.key === ' ' && target?.closest('button, a, summary, [role="button"]')) return false // it presses that
  // (menus and lists stay in the page when they're shut)
  const over = document.querySelectorAll('[role="dialog"], .mantine-Menu-dropdown, .mantine-Popover-dropdown')
  return ![...over].some((el) => el.getClientRects().length > 0)
}

/** Runs `act` when the player presses `key` on its own (or with ⌘ or Ctrl, when `command`). */
export function useShortcut(key: string, act: () => void, { command = false, when = true }: { command?: boolean; when?: boolean } = {}) {
  const latest = useRef(act)
  useEffect(() => {
    latest.current = act
  })
  useEffect(() => {
    if (!when) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() !== key || event.altKey || event.shiftKey || (event.metaKey || event.ctrlKey) !== command || !free(event)) return
      event.preventDefault()
      latest.current()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [key, command, when])
}
