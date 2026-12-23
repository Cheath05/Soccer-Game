// The debug overlay (?debug=1), over the tactical view: team lines, where everyone is heading, who's
// pressing, and the options of the man on the ball.

import type { Cast } from './bodies'
import { PITCH_WIDTH, type PlayerInfo } from './pitch'
import type { DebugSnapshot } from './protocol'
import type { Tactical } from './tactical'

/** The newest snapshot at or before match time ``t`` (the buffer is in time order). */
export function debugAt(buffer: DebugSnapshot[], t: number): DebugSnapshot | null {
  let found: DebugSnapshot | null = null
  for (const snap of buffer) {
    if (snap.t > t) break
    found = snap
  }
  return found
}

export function drawDebug(ctx: CanvasRenderingContext2D, view: Tactical, cast: Cast, dbg: DebugSnapshot, lineup: PlayerInfo[]) {
  const { scale } = view
  const line = (xa: number, ya: number, xb: number, yb: number) => {
    ctx.beginPath()
    ctx.moveTo(view.sx(xa, ya), view.sy(xa, ya))
    ctx.lineTo(view.sx(xb, yb), view.sy(xb, yb))
    ctx.stroke()
  }
  ctx.save()
  dbg.teams.forEach((team, t) => {
    if (team.back === undefined || team.front === undefined) return
    ctx.setLineDash([6, 4])
    ctx.lineWidth = 1.5
    ctx.strokeStyle = cast.colour(t)
    line(team.back, 0, team.back, PITCH_WIDTH)
    if (team.mid != null) line(team.mid, 0, team.mid, PITCH_WIDTH)
    line(team.front, 0, team.front, PITCH_WIDTH)
    if (team.offside != null) {
      ctx.setLineDash([2, 3])
      ctx.strokeStyle = 'rgba(255,255,255,0.75)'
      line(team.offside, 0, team.offside, PITCH_WIDTH)
    }
  })
  ctx.setLineDash([])
  ctx.textAlign = 'left'
  ctx.textBaseline = 'alphabetic'

  // where each player is heading: red when he's sprinting
  for (const p of lineup) {
    const man = cast.men[p.index]
    const tx = dbg.targets[p.index * 2]
    const ty = dbg.targets[p.index * 2 + 1]
    if (!p.active || !man.on || Number.isNaN(tx)) continue
    const urgent = dbg.urgent.includes(p.index)
    ctx.strokeStyle = urgent ? 'rgba(255,90,90,0.95)' : 'rgba(255,255,255,0.5)'
    ctx.lineWidth = urgent ? 1.8 : 1
    line(man.ex, man.ey, tx, ty)
    ctx.beginPath()
    ctx.arc(view.sx(tx, ty), view.sy(tx, ty), 2, 0, Math.PI * 2)
    ctx.fillStyle = ctx.strokeStyle
    ctx.fill()
    if (dbg.running.includes(p.index)) {
      ctx.fillStyle = '#ffe066'
      ctx.font = `bold ${Math.max(9, Math.round(scale * 1.1))}px system-ui, sans-serif`
      ctx.fillText('run', view.sx(tx, ty) + 4, view.sy(tx, ty) - 4)
    }
  }
  // pressers: a yellow ring
  ctx.strokeStyle = '#ffd43b'
  ctx.lineWidth = 2
  for (const team of dbg.teams) {
    for (const i of team.pressers ?? []) {
      const { ex, ey } = cast.men[i]
      ctx.beginPath()
      ctx.arc(view.sx(ex, ey), view.sy(ex, ey), Math.max(8, scale * 2), 0, Math.PI * 2)
      ctx.stroke()
    }
  }
  // the best options of the man on the ball, and the one he took
  const decision = dbg.decision && dbg.decision.player === dbg.owner ? dbg.decision : null
  if (decision && decision.player >= 0) {
    const from = cast.men[decision.player]
    ctx.font = `${Math.max(9, Math.round(scale * 1.05))}px ui-monospace, monospace`
    for (const option of decision.options) {
      if (!option.target) continue
      const [ox, oy] = option.target
      ctx.strokeStyle = option.chosen ? '#66d9e8' : 'rgba(102,217,232,0.4)'
      ctx.lineWidth = option.chosen ? 2 : 1
      line(from.ex, from.ey, ox, oy)
      ctx.fillStyle = option.chosen ? '#66d9e8' : 'rgba(102,217,232,0.75)'
      const estimate = option.estimate != null ? ` ${Math.round(option.estimate * 100)}%` : ''
      ctx.fillText(`${option.kind} ${option.utility.toFixed(3)}${estimate}`, view.sx(ox, oy) + 4, view.sy(ox, oy) + 10)
    }
  }
  // and in words
  const number = (i: number) => lineup.find((p) => p.index === i)?.number ?? '?'
  const chosen = decision?.options.find((o) => o.chosen)
  const lines = [
    `${dbg.clock}  tick ${dbg.tick}  ${dbg.state}` +
      (dbg.restart ? `  ${dbg.restart.kind}${dbg.restart.variant ? `/${dbg.restart.variant}` : ''} ${dbg.restart.wait}s` : ''),
    ...dbg.teams.map(
      (team, t) =>
        `${t === 0 ? 'Home' : 'Away'} ${team.phase ?? '-'}  lines ${team.back?.toFixed(0) ?? '-'}-${team.mid != null ? `${team.mid.toFixed(0)}-` : ''}${team.front?.toFixed(0) ?? '-'}  ` +
        `width ${team.width?.toFixed(0) ?? '-'}  pressing ${team.pressers?.length ?? 0}`,
    ),
    decision && chosen ? `On the ball #${number(decision.player)}: ${chosen.kind} (${chosen.utility.toFixed(3)})` : 'On the ball: -',
  ]
  ctx.font = '11px ui-monospace, monospace'
  const width = Math.max(...lines.map((l) => ctx.measureText(l).width)) + 12
  ctx.fillStyle = 'rgba(0,0,0,0.6)'
  ctx.fillRect(8, 8, width, lines.length * 14 + 8)
  ctx.fillStyle = '#ffffff'
  ctx.textBaseline = 'top'
  lines.forEach((text, k) => ctx.fillText(text, 14, 13 + k * 14))
  ctx.restore()
}
