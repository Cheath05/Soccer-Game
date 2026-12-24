import { useEffect, useState } from 'react'

import type { LiveCopy } from './copy'

const QUICK = 8 // match seconds a real second at 1x: nobody runs like this, so say why
const LOOK = 250 // milliseconds between looks at it

/** Says so while the match is speeding on between things worth seeing. */
export default function PaceNote({ copy }: { copy: LiveCopy }) {
  const [quick, setQuick] = useState(false)
  useEffect(() => {
    const timer = window.setInterval(() => {
      const { sync, playhead, state } = copy
      setQuick(!!sync && playhead !== null && !state?.holding && sync.pace.at(playhead) >= QUICK)
    }, LOOK)
    return () => window.clearInterval(timer)
  }, [copy])
  return (
    <div className="fs-live-pace" data-on={quick || undefined} aria-hidden>
      <b>»</b> Fast-forward
    </div>
  )
}
