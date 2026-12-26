/** The match has the whole window: the page behind it stays put, and out of the keyboard's way. Returns
 * the way to put it back. */
export function coverPage(): () => void {
  const { overflow } = document.body.style
  document.body.style.overflow = 'hidden'
  const behind = document.querySelectorAll('.mantine-AppShell-header, .mantine-AppShell-navbar, .mantine-AppShell-footer')
  for (const part of behind) part.toggleAttribute('inert', true)
  return () => {
    for (const part of behind) part.toggleAttribute('inert', false)
    document.body.style.overflow = overflow
  }
}
