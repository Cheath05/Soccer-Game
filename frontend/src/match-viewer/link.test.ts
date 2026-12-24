import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Message } from './copy'
import { Link, type LinkState } from './link'

/** A socket that does what the test says. */
class Socket {
  static readonly OPEN = 1
  static readonly all: Socket[] = []
  readyState = 1
  sent: string[] = []
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: ((event: { code: number }) => void) | null = null
  constructor() {
    Socket.all.push(this)
  }
  send(text: string) {
    this.sent.push(text)
  }
  close() {
    this.readyState = 3
  }
  says(message: Message) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
  drops(code = 1006) {
    this.readyState = 3
    this.onclose?.({ code })
  }
}
const newest = () => Socket.all.at(-1)!

function line() {
  const heard: Message[] = []
  const states: LinkState[] = []
  const link = new Link('ws://x', (m) => heard.push(m), (s) => states.push(s))
  link.open()
  newest().says({ type: 'init' })
  return { link, heard, states }
}

describe("the page's line to the match", () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.stubGlobal('WebSocket', Socket)
    Socket.all.length = 0
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('is picked up again by itself when it drops', () => {
    const { heard, states } = line()
    newest().drops()
    expect(states).toEqual(['open', 'lost'])
    vi.advanceTimersByTime(250)
    expect(Socket.all).toHaveLength(2)
    newest().drops() // the server isn't back yet
    vi.advanceTimersByTime(1000)
    newest().says({ type: 'init' })
    expect(states).toEqual(['open', 'lost', 'lost', 'open'])
    expect(heard).toHaveLength(2)
  })

  it('gives up after a while, and tries again when asked', () => {
    const { link, states } = line()
    for (let i = 0; i < 6; i++) {
      newest().drops()
      vi.advanceTimersByTime(60_000)
    }
    expect(states.at(-1)).toBe('down')
    const tried = Socket.all.length
    vi.advanceTimersByTime(600_000)
    expect(Socket.all).toHaveLength(tried)
    link.open()
    newest().says({ type: 'init' })
    expect(states.at(-1)).toBe('open')
  })

  it('leaves the match to another tab that has taken it, until asked for it back', () => {
    const { link, heard, states } = line()
    const socket = newest()
    socket.says({ type: 'taken', message: 'elsewhere' })
    socket.drops(1000)
    vi.advanceTimersByTime(60_000)
    expect(states.at(-1)).toBe('taken')
    expect(Socket.all).toHaveLength(1)
    expect(heard).toHaveLength(1) // only the opening
    link.open()
    expect(Socket.all).toHaveLength(2)
  })

  it('is done with when the match is over, or on an error that has nothing to do with a command', () => {
    for (const last of [{ type: 'end' }, { type: 'error', message: "this match isn't today" }]) {
      const { heard, states } = line()
      const tried = Socket.all.length
      newest().says({ type: 'error', message: 'no subs left', cmd_id: 4 }) // a command refused: carry on
      expect(states.at(-1)).toBe('open')
      newest().says(last)
      vi.advanceTimersByTime(60_000)
      expect(states.at(-1)).toBe('closed')
      expect(heard.at(-1)).toEqual(last)
      expect(Socket.all).toHaveLength(tried)
    }
  })

  it('says so when nobody is signed in any more, and stops trying', () => {
    const { heard, states } = line()
    newest().drops(4401)
    vi.advanceTimersByTime(60_000)
    expect(states.at(-1)).toBe('closed')
    expect(heard.at(-1)!.message).toContain('signed out')
    expect(Socket.all).toHaveLength(1)
  })

  it('sends only while it is open, and stays hung up', () => {
    const { link } = line()
    const socket = newest()
    link.send({ type: 'pause' })
    expect(socket.sent).toEqual(['{"type":"pause"}'])
    socket.drops()
    link.send({ type: 'resume' })
    expect(socket.sent).toHaveLength(1)
    link.close()
    vi.advanceTimersByTime(60_000)
    expect(Socket.all).toHaveLength(1)
  })
})
