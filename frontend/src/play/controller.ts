// The controller in somebody's hands, wherever it comes from. The iPhone, iPad and Mac apps read it
// themselves and hand it to the page (ios/Footsim/Pad.swift: a web view only has the browser's own
// gamepads while it has the keyboard); a browser has the Gamepad API; and a keyboard will do.

/** The buttons, by their place among the browser's own numbers for them. */
export const BIT = { cross: 0, circle: 1, square: 2, triangle: 3, l1: 4, r1: 5, l2: 6, r2: 7, create: 8, options: 9, up: 12, down: 13, left: 14, right: 15 } as const
export type Button = keyof typeof BIT

/** How it stands: the sticks (right and down are +), and a bit for each button that's down. */
export interface Raw {
  x: number
  y: number
  rx: number
  ry: number
  down: number
}

export const REST: Raw = { x: 0, y: 0, rx: 0, ry: 0, down: 0 }
export const isDown = (raw: Raw, button: Button) => (raw.down & (1 << BIT[button])) !== 0

const KEYS: Record<string, Button> = {
  KeyK: 'cross', Space: 'cross', KeyL: 'circle', KeyJ: 'square', KeyI: 'triangle', KeyU: 'l1', KeyO: 'r1', KeyH: 'l2', ShiftLeft: 'r2', ShiftRight: 'r2', Escape: 'options',
}
const WAYS: Record<string, [x: number, y: number]> = {
  KeyW: [0, -1], KeyS: [0, 1], KeyA: [-1, 0], KeyD: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0],
}
const ARROWS: Record<string, Button> = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' }
const SKILL = 'KeyP'

type Bridge = { postMessage: (message: unknown) => void } | undefined
declare global {
  interface Window {
    /** The apps' way in: the controller's name (null: there isn't one) and how it stands. */
    footsimPad?: (name: string | null, down: number, x: number, y: number, rx: number, ry: number) => void
  }
}
const bridge = (): Bridge => (typeof window === 'undefined' ? undefined : window.webkit?.messageHandlers?.pad)

class Controller {
  /** What it calls itself, or null while there's none. */
  name: string | null = null
  private pad: Raw = REST
  private readonly keys = new Set<string>()
  private users = 0
  private typists = 0 // of them, how many want the keyboard's keys too
  private frame = 0
  private readonly watchers = new Set<() => void>()
  private readonly feelers = new Set<(raw: Raw) => void>()

  /** How it stands now, with the keyboard's part. */
  get raw(): Raw {
    const { pad, keys } = this
    if (!keys.size) return pad
    let { x, y, rx, down } = pad
    let [kx, ky] = [0, 0]
    for (const key of keys) {
      const way = WAYS[key]
      if (way) {
        kx += way[0]
        ky += way[1]
      }
      const button = KEYS[key] ?? ARROWS[key]
      if (button) down |= 1 << BIT[button]
      if (key === SKILL) rx = 1
    }
    if (kx || ky) {
      const long = Math.hypot(kx, ky)
      x = kx / long
      y = ky / long
    }
    return { ...pad, x, y, rx, down }
  }

  /** Read it for as long as this is wanted. ``feel`` is given it as often as the screen is drawn, and
   * at once when the app says it has changed. ``keys``: the keyboard will do instead. Returns the way to
   * stop. */
  use(feel: (raw: Raw) => void, keys: boolean): () => void {
    this.feelers.add(feel)
    if (keys) this.typists++
    if (this.users++ === 0) this.start()
    return () => {
      this.feelers.delete(feel)
      if (keys && --this.typists === 0) this.keys.clear()
      if (--this.users === 0) this.stop()
    }
  }

  readonly subscribe = (watcher: () => void) => {
    this.watchers.add(watcher)
    return () => this.watchers.delete(watcher)
  }

  /** Shake it: how hard (0-1) and for how long (milliseconds). False if there's nothing to shake. */
  rumble(hard: number, ms: number): boolean {
    if (!this.users || !this.name) return false
    const app = bridge()
    if (app) {
      app.postMessage({ rumble: hard, ms })
      return true
    }
    const pad = browserPad()
    void pad?.vibrationActuator?.playEffect('dual-rumble', { duration: ms, strongMagnitude: hard, weakMagnitude: hard * 0.6 }).catch(() => undefined)
    return true
  }

  private start() {
    window.footsimPad = (name, down, x, y, rx, ry) => {
      this.pad = { down, x, y, rx, ry }
      this.named(name)
      this.tell()
    }
    bridge()?.postMessage('start')
    window.addEventListener('keydown', this.key)
    window.addEventListener('keyup', this.key)
    window.addEventListener('blur', this.letGo)
    const look = () => {
      this.frame = requestAnimationFrame(look)
      if (!bridge()) this.poll()
      this.tell()
    }
    this.frame = requestAnimationFrame(look)
  }

  private stop() {
    cancelAnimationFrame(this.frame)
    bridge()?.postMessage('stop')
    delete window.footsimPad
    window.removeEventListener('keydown', this.key)
    window.removeEventListener('keyup', this.key)
    window.removeEventListener('blur', this.letGo)
    this.letGo()
  }

  private readonly letGo = () => {
    this.keys.clear()
    this.pad = REST
  }

  private poll() {
    const pad = browserPad()
    this.pad = pad ? fromBrowser(pad) : REST
    this.named(pad?.id ?? null)
  }

  private named(name: string | null) {
    if (name === this.name) return
    this.name = name
    for (const watcher of this.watchers) watcher()
  }

  private tell() {
    const { raw } = this
    for (const feel of this.feelers) feel(raw)
  }

  private readonly key = (event: KeyboardEvent) => {
    const { code } = event
    if (!(code in KEYS || code in WAYS || code === SKILL)) return
    if (event.type === 'keyup') {
      this.keys.delete(code)
      return
    }
    // typing, or the space bar on a button: it's theirs
    const at = event.target as HTMLElement | null
    if (!this.typists || event.metaKey || event.ctrlKey || event.altKey || at?.closest('input, textarea, select, [role="option"]')) return
    if (code === 'Space' && at?.closest('button, a')) return
    event.preventDefault() // the page doesn't scroll
    this.keys.add(code)
  }
}

const browserPad = (): Gamepad | null => navigator.getGamepads?.().find((pad) => pad?.connected && pad.mapping === 'standard') ?? null

export function fromBrowser(pad: Pick<Gamepad, 'axes' | 'buttons'>): Raw {
  let down = 0
  pad.buttons.forEach((button, i) => {
    if (i < 16 && (button.pressed || button.value > 0.3)) down |= 1 << i
  })
  const [x = 0, y = 0, rx = 0, ry = 0] = pad.axes
  return { x, y, rx, ry, down }
}

export const controller = new Controller()
