// The page's line to the server while a match is on. If it drops (a phone that has been asleep, a
// server that was restarted) it's picked up again by itself, and the match waits where it was: the
// server pauses one that nobody's watching.

import type { Message } from './copy'

export type LinkState =
  | 'open'
  | 'lost' // dropped, and being tried again
  | 'down' // it hasn't come back: the player can try again
  | 'taken' // the match is being watched somewhere else now
  | 'closed' // there's nothing more to come: it's over, or it can't be shown

const WAITS = [250, 1000, 2000, 4000, 8000] // milliseconds before each try
const SIGNED_OUT = 4401 // how the server closes on somebody who isn't signed in

export class Link {
  private ws: WebSocket | null = null
  private timer: ReturnType<typeof setTimeout> | undefined
  private tries = 0
  private readonly url: string
  private readonly hear: (message: Message) => void
  private readonly tell: (state: LinkState) => void

  constructor(url: string, hear: (message: Message) => void, tell: (state: LinkState) => void) {
    this.url = url
    this.hear = hear
    this.tell = tell
  }

  /** Open the line, or have the match back from wherever it has gone. */
  open() {
    this.close()
    const ws = new WebSocket(this.url)
    this.ws = ws
    ws.onmessage = (event) => {
      const message = JSON.parse(event.data as string) as Message
      if (message.type === 'init') {
        this.tries = 0
        this.tell('open')
      }
      // the last thing it has to say: when it closes now, that's that
      const last = message.type === 'end' || message.type === 'taken' || (message.type === 'error' && message.cmd_id == null)
      if (last) {
        this.close()
        this.tell(message.type === 'taken' ? 'taken' : 'closed')
      }
      if (message.type !== 'taken') this.hear(message)
    }
    // (an error is always followed by a close)
    ws.onclose = (event) => {
      this.ws = null
      if (event.code === SIGNED_OUT) {
        this.tell('closed')
        this.hear({ type: 'error', message: "You're signed out. Sign in again to go back to the match: it's waiting where it was." })
      } else if (this.tries < WAITS.length) {
        this.tell('lost')
        this.timer = setTimeout(() => this.open(), WAITS[this.tries++])
      } else {
        this.tries = 0
        this.tell('down')
      }
    }
  }

  send(message: Message) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message))
  }

  /** Hang up, and stay that way. */
  close() {
    clearTimeout(this.timer)
    const { ws } = this
    this.ws = null
    if (!ws) return
    ws.onmessage = ws.onclose = null
    ws.close()
  }
}
