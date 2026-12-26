import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, ApiError } from './client'

/** Something that went wrong, kept for the player to send on (api/problem_log.py). */
export interface Problem {
  at: string
  version: string
  doing: string
  career: string | null
  error: string
  trace: string[]
  times: number
}

const PROBLEMS = ['problems']
const PLACES = 14
const MOST = 10 // a page that breaks over and over is one problem

export const useProblems = () => useQuery({ queryKey: PROBLEMS, queryFn: () => api.get<Problem[]>('/problems'), staleTime: 0 })

export function useClearProblems() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<Problem[]>('/problems'),
    onSuccess: (left) => client.setQueryData(PROBLEMS, left),
  })
}

let sent = 0

/** Not the pages' fault: an answer the server gave (it keeps its own), the server out of reach (the
 * app asleep), a request given up, or the browser's own chatter about layout. */
export function isOurs(error: unknown): boolean {
  if (error instanceof ApiError || error === null || error === undefined) return false
  const words = error instanceof Error ? `${error.name}: ${error.message}` : String(error)
  return !/AbortError|Failed to fetch|Load failed|NetworkError|network connection was lost|ResizeObserver loop/i.test(words)
}

/** Keep something that broke in the pages themselves. */
export function noteProblem(error: unknown): void {
  if (!isOurs(error) || sent >= MOST) return
  sent += 1
  const { name, message, stack } = error instanceof Error ? error : { name: 'Error', message: String(error), stack: '' }
  const trace = (stack ?? '')
    .split('\n')
    .map((line) => line.trim().replaceAll(window.location.origin, ''))
    .filter((line) => line !== '' && !line.includes(message))
    .slice(0, PLACES)
  const body = { doing: `the page ${window.location.pathname}`.slice(0, 300), error: `${name}: ${message}`.slice(0, 2000), trace }
  api.post<Problem[]>('/problems', body).catch(() => undefined) // out of reach: nowhere to keep it
}

export function watchForProblems(): void {
  window.addEventListener('error', (e) => noteProblem(e.error ?? e.message))
  window.addEventListener('unhandledrejection', (e) => noteProblem(e.reason))
}

/** All of them as one piece of text to paste in a message. */
export const asText = (problems: Problem[]): string =>
  problems
    .map((p) =>
      [
        `${p.at}  v${p.version}${p.times > 1 ? `  (${p.times} times)` : ''}`,
        `While: ${p.doing}`,
        ...(p.career ? [`Career: ${p.career}`] : []),
        p.error,
        ...p.trace.map((line) => `  ${line}`),
      ].join('\n'),
    )
    .join('\n\n')
