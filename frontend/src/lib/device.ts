import { useMediaQuery } from '@mantine/hooks'
import { useEffect, useState } from 'react'

// The single place the app decides "phone" versus "computer". `phone` follows the viewport width
// (below Mantine's `sm` breakpoint, 48em, the same one AppShell uses to fold the menu away);
// `touch` follows the primary pointer. Never sniff the user agent.
export function useDevice(): { phone: boolean; touch: boolean } {
  // getInitialValueInEffect: false reads the real value on the first render, so a phone never
  // flashes the computer layout.
  const phone = useMediaQuery('(max-width: 47.99em)', false, { getInitialValueInEffect: false })
  const touch = useMediaQuery('(pointer: coarse)', false, { getInitialValueInEffect: false })
  return { phone: !!phone, touch: !!touch }
}

/** How tall the window is with all of the browser's bars showing (CSS pixels). A phone's browser puts
 * them away and brings them back as the page is scrolled: something sized by this keeps its size. */
export function useTall(): number {
  const [tall, setTall] = useState(() => window.innerHeight)
  useEffect(() => {
    const ruler = document.createElement('div')
    ruler.style.cssText = 'position: fixed; top: 0; width: 0; height: 100svh; visibility: hidden; pointer-events: none'
    document.body.append(ruler)
    const watcher = new ResizeObserver(() => setTall(ruler.offsetHeight || window.innerHeight))
    watcher.observe(ruler)
    return () => {
      watcher.disconnect()
      ruler.remove()
    }
  }, [])
  return tall
}
