// A live match in the page: its connection (link.ts), the page's copy of it (copy.ts), and commands.

import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'

import { LiveCopy, type Message } from './copy'
import { Link, type LinkState } from './link'
import type { LiveState } from './protocol'

export interface LiveMatch {
  /** How it stands, for the page: a new one only when something the page shows has changed. */
  live: LiveState | null
  /** The latest of it, and what the picture is made from. */
  copy: LiveCopy
  link: LinkState
  error: string | null // the match can't be shown
  notice: string | null // a command was refused
  ended: boolean
  send: (message: Message) => void
  /** Tell it something that needs no answer, many times a second (play/). */
  tell: (message: Message) => void
  /** Have the match back, after the line went or somebody else took it. */
  again: () => void
}

/** ``path``: where the match is, on this server. */
export function useLiveMatch(path: string): LiveMatch {
  const queryClient = useQueryClient()
  const [copy] = useState(() => new LiveCopy())
  const line = useRef<Link | null>(null)
  const nextId = useRef(1)
  const [live, setLive] = useState<LiveState | null>(null)
  const [link, setLink] = useState<LinkState>('open')
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [ended, setEnded] = useState(false)

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(null), 4000)
    return () => window.clearTimeout(timer)
  }, [notice])

  const send = useCallback((message: Message) => line.current?.send({ ...message, cmd_id: nextId.current++ }), [])
  const tell = useCallback((message: Message) => line.current?.send(message), [])
  const again = useCallback(() => {
    setLink('lost')
    line.current?.open()
  }, [])

  useEffect(() => {
    const hear = (msg: Message) => {
      if (msg.type === 'error') {
        // A refused command is shown briefly; a failure without a command ends the view.
        if (msg.cmd_id == null) setError(msg.message)
        else setNotice(msg.message)
        return
      }
      if (copy.take(msg, performance.now())) setLive(copy.state)
      if (msg.type === 'end') {
        setEnded(true)
        void queryClient.invalidateQueries()
      }
    }
    const say = (state: LinkState) => {
      if (state !== 'open' && state !== 'closed') copy.stop()
      setLink(state)
    }
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const it = new Link(`${protocol}://${window.location.host}${path}`, hear, say)
    line.current = it
    it.open()
    return () => it.close()
  }, [path, queryClient, copy])

  return { live, copy, link, error, notice, ended, send, tell, again }
}
