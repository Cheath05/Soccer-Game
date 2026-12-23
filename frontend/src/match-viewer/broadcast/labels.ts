// Names in the picture. Each is written once to its own small canvas and copied from there.

import type { Man } from '../bodies'

interface Label {
  canvas: HTMLCanvasElement
  w: number // CSS pixels
  h: number
}

const FONT = "'Barlow Condensed', 'Helvetica Neue', Arial, sans-serif"

export class Labels {
  private readonly made = new Map<string, Label>()

  private get(text: string, size: number, strong: boolean, dpr: number): Label {
    const key = `${text}|${size}|${strong ? 1 : 0}|${dpr}`
    let label = this.made.get(key)
    if (label) return label
    if (this.made.size > 240) this.made.clear() // sizes and players come and go
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')!
    const font = `${strong ? 700 : 600} ${size}px ${FONT}`
    ctx.font = font
    const w = Math.ceil(ctx.measureText(text).width) + 6
    const h = Math.ceil(size * 1.3) + 2
    canvas.width = Math.ceil(w * dpr)
    canvas.height = Math.ceil(h * dpr)
    ctx.scale(dpr, dpr)
    ctx.font = font
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.lineJoin = 'round'
    ctx.lineWidth = strong ? 3 : 2.6
    ctx.strokeStyle = 'rgba(8,14,12,0.78)'
    ctx.strokeText(text, w / 2, h / 2)
    ctx.fillStyle = strong ? '#ffffff' : 'rgba(255,255,255,0.92)'
    ctx.fillText(text, w / 2, h / 2)
    label = { canvas, w, h }
    this.made.set(key, label)
    return label
  }

  /** ``man``'s name with its foot at (``x``, ``y``). */
  draw(ctx: CanvasRenderingContext2D, man: Man, x: number, y: number, size: number, strong: boolean, dpr: number) {
    const label = this.get(man.name, size, strong, dpr)
    ctx.drawImage(label.canvas, Math.round((x - label.w / 2) * dpr) / dpr, Math.round((y - label.h) * dpr) / dpr, label.w, label.h)
  }

  /** The font has arrived: write them all again. */
  reset() {
    this.made.clear()
  }
}
