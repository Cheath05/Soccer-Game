// Adapted from CFB Coach's lib/live/haptics.ts.
// Taps on the phone for the big moments. A web view on an iPhone has no navigator.vibrate, so the app
// round it can listen on a script-message handler named "haptic" and play the system's own feedback; a
// browser that can vibrate gets a short buzz; anything else, nothing.

import { controller } from '../play/controller'
import { getSettings } from './settings'

export type HapticKind = 'light' | 'medium' | 'heavy' | 'success' | 'warning'

declare global {
  interface Window {
    webkit?: { messageHandlers?: Record<string, { postMessage: (message: unknown) => void } | undefined> }
  }
}

/** The buzz (milliseconds on, off, on…) for navigator.vibrate. */
const BUZZ: Record<HapticKind, number[]> = {
  light: [12],
  medium: [22],
  heavy: [40],
  success: [30, 60, 30],
  warning: [60, 80, 60],
}

/** How a controller has it: how hard (0-1), and for how long (milliseconds). */
const SHAKE: Record<HapticKind, [number, number]> = { light: [0.25, 70], medium: [0.45, 110], heavy: [0.8, 180], success: [1, 420], warning: [0.7, 300] }

/** A tap of this kind, if the player wants them and the device can. */
export function haptic(kind: HapticKind | null) {
  if (!kind || typeof window === 'undefined' || !getSettings().vibration) return
  if (controller.rumble(...SHAKE[kind])) return // it's in his hands
  const handler = window.webkit?.messageHandlers?.haptic
  if (handler) {
    handler.postMessage(kind)
    return
  }
  const nav = globalThis.navigator as Navigator | undefined
  if (nav && typeof nav.vibrate === 'function') {
    try {
      nav.vibrate(BUZZ[kind])
    } catch {
      // some browsers refuse without a recent tap: nothing to do
    }
  }
}
