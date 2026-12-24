import { ActionIcon, Box, Popover, Slider, Stack, Switch, Text } from '@mantine/core'
import { useState, type ReactNode } from 'react'

import { useDevice } from '../lib/device'
import { haptic } from './haptics'
import { setSettings, useSettings, type ViewChoice } from './settings'
import { sound } from './sound'

const line = { fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

/** Sound on or off, from a tap: a browser only lets a page make its first sound inside one. */
function turnSound(on: boolean, volume: number) {
  const loud = on && volume < 5 ? 60 : volume
  setSettings({ sound: on, volume: loud })
  sound.configure(on, loud)
  if (on) sound.unlock()
}

/** Sound on or off, with one tap. */
export function SoundButton({ size }: { size: number }) {
  const { sound: on, volume } = useSettings()
  return (
    <ActionIcon variant="default" radius="xl" size={size} aria-label="Sound" aria-pressed={on} onClick={() => turnSound(!on, volume)}>
      <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" {...line}>
        <path d="M4 9.500v5h3.500L12 18.500v-13L7.500 9.500z" fill="currentColor" />
        {on ? <path d="M15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11" /> : <path d="m16 9.500 5 5M21 9.500l-5 5" />}
      </svg>
    </ActionIcon>
  )
}

/** The picture over the whole window, or back among the rest of the page. */
export function FullButton({ size }: { size: number }) {
  const { full } = useSettings()
  return (
    <ActionIcon variant="default" radius="xl" size={size} aria-label="Full screen" aria-pressed={full} onClick={() => setSettings({ full: !full })}>
      <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" {...line}>
        <path d={full ? 'M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5' : 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5'} />
      </svg>
    </ActionIcon>
  )
}

/** How the match is shown and heard on this device: names, the radar, the volume, vibration.
 * ``more``: controls the bar has no room for, given a way to put this away. */
export default function WatchOptions({ view, size, more }: { view: ViewChoice; size: number; more?: (close: () => void) => ReactNode }) {
  const settings = useSettings()
  const { touch } = useDevice()
  const [opened, setOpened] = useState(false)
  const [volume, setVolume] = useState<number | null>(null) // while the thumb is held
  const { names } = settings
  const row = { body: { justifyContent: 'space-between', width: '100%' }, labelWrapper: { flex: 1 } } as const
  const toggle = { size: touch ? 'md' : 'sm', labelPosition: 'left', styles: row } as const
  return (
    <Popover opened={opened} onChange={setOpened} position="top-end" width={270} shadow="md" radius="lg" trapFocus zIndex={320}>
      <Popover.Target>
        <ActionIcon variant="default" radius="xl" size={size} aria-label="Picture and sound" onClick={() => setOpened((o) => !o)}>
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" {...line}>
            <path d="M4 7h9M18 7h2M4 17h2M11 17h9" />
            <circle cx="15.500" cy="7" r="2.500" />
            <circle cx="8.500" cy="17" r="2.500" />
          </svg>
        </ActionIcon>
      </Popover.Target>
      <Popover.Dropdown>
        <Stack gap={touch ? 'md' : 'sm'} mah="min(70vh, 420px)" style={{ overflowY: 'auto' }}>
          {more?.(() => setOpened(false))}
          <Switch {...toggle} label="Everyone's name" checked={names[view]} onChange={(e) => setSettings({ names: { ...names, [view]: e.currentTarget.checked } })} />
          {view === 'broadcast' && <Switch {...toggle} label="Radar" checked={settings.radar} onChange={(e) => setSettings({ radar: e.currentTarget.checked })} />}
          <Switch
            {...toggle}
            label="Speed through quiet play"
            description="Off: a half takes about ten minutes"
            checked={settings.quick}
            onChange={(e) => setSettings({ quick: e.currentTarget.checked })}
          />
          <Switch {...toggle} label="Sound" checked={settings.sound} onChange={(e) => turnSound(e.currentTarget.checked, settings.volume)} />
          {settings.sound && (
            <Box>
              <Text size="sm" mb={6}>
                Volume
              </Text>
              <Slider
                min={0}
                max={100}
                step={5}
                label={null}
                size={touch ? 'lg' : 'md'}
                thumbSize={touch ? 26 : undefined}
                thumbLabel="Volume"
                value={volume ?? settings.volume}
                onChange={setVolume}
                onChangeEnd={(v) => {
                  setVolume(null)
                  setSettings({ volume: v })
                  sound.preview(true, v)
                }}
              />
            </Box>
          )}
          {touch && (
            <Switch
              {...toggle}
              label="Vibration"
              description="In the app: a tap for shots, saves and goals"
              checked={settings.vibration}
              onChange={(e) => {
                setSettings({ vibration: e.currentTarget.checked })
                haptic('light')
              }}
            />
          )}
        </Stack>
      </Popover.Dropdown>
    </Popover>
  )
}
