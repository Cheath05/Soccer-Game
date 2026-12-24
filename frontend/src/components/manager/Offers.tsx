import { Badge, Button, Card, Group, Menu, Modal, Stack, Text } from '@mantine/core'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { type JobOffer, type Manager, useAskForMore, useDecline, useSign } from '../../api/manager'
import { longDate, money } from '../../lib/format'
import ClubLink from '../ClubLink'

/** The contracts on the table: sign, ask for more (once), or turn down. */
export default function Offers({ me }: { me: Manager }) {
  const [signing, setSigning] = useState<JobOffer | null>(null)
  const [said, setSaid] = useState<string | null>(null)
  const ask = useAskForMore()
  const decline = useDecline()
  const sign = useSign()
  const navigate = useNavigate()
  const busy = ask.isPending || decline.isPending || sign.isPending
  const error = ask.error ?? decline.error ?? sign.error
  if (!me.offers.length && !said && !error) return null

  const onSign = (offer: JobOffer) =>
    sign.mutate(offer.club.id, {
      onSuccess: () => {
        setSigning(null)
        setSaid(null)
        if (!offer.renewal) void navigate({ to: '/' })
      },
      onError: () => setSigning(null),
    })

  return (
    <Stack gap="sm">
      {me.offers.map((offer) => (
        <Card key={offer.club.id} withBorder style={{ borderColor: 'var(--fs-accent)' }}>
          <Group justify="space-between" gap="md">
            <div>
              <Group gap="xs">
                <Text fw={700}>
                  {offer.renewal ? 'New contract at your club' : <ClubLink club={offer.club} />}
                </Text>
                {!offer.renewal && <Badge variant="light">{offer.college ? 'NCAA' : (offer.league ?? 'Club')}</Badge>}
              </Group>
              <Text size="lg" className="fs-num">
                {money(offer.salary_eur)} a year · {offer.years} years
              </Text>
              <Text size="sm" c="dimmed">
                You earn {money(me.salary_eur)} now. Answer by {longDate(offer.until)}.
              </Text>
            </div>
            <Group gap={6} wrap="nowrap">
              <Button px="md" disabled={busy} onClick={() => (offer.renewal ? onSign(offer) : setSigning(offer))}>
                {offer.renewal ? 'Sign' : 'Take the job'}
              </Button>
              <Menu>
                <Menu.Target>
                  <Button px="md" variant="default" disabled={busy || offer.talked}>
                    {offer.talked ? 'Final offer' : 'Ask for more'}
                  </Button>
                </Menu.Target>
                <Menu.Dropdown>
                  <Menu.Label>You can ask once</Menu.Label>
                  {me.rises.map((percent) => (
                    <Menu.Item
                      key={percent}
                      onClick={() => ask.mutate({ clubId: offer.club.id, percent }, { onSuccess: (r) => setSaid(r.said) })}
                    >
                      {percent}% more
                    </Menu.Item>
                  ))}
                </Menu.Dropdown>
              </Menu>
              <Button px="xs" variant="subtle" color="gray" disabled={busy} onClick={() => decline.mutate(offer.club.id)}>
                Turn down
              </Button>
            </Group>
          </Group>
        </Card>
      ))}
      {said && <Text role="status">{said}</Text>}
      {error && <Text c="red">{error.message}</Text>}
      <Modal opened={signing !== null} onClose={() => setSigning(null)} title="Take the job?" centered>
        {signing && (
          <Stack>
            <Text>
              You start at {signing.club.name} today, on {money(signing.salary_eur)} a year. Your savings and skills come with you
              {me.club ? `, and ${me.club.club.name} find somebody else` : ''}.
            </Text>
            {me.club && signing.college !== me.club.college && (
              <Text size="sm" c="dimmed">
                {signing.college
                  ? 'In the NCAA you recruit from high schools. There are no transfers or wages.'
                  : 'At a professional club you buy, sell and pay players. There’s no recruiting class.'}
              </Text>
            )}
            <Group justify="flex-end">
              <Button variant="default" onClick={() => setSigning(null)}>
                Not yet
              </Button>
              <Button loading={sign.isPending} onClick={() => onSign(signing)}>
                Take the job
              </Button>
            </Group>
          </Stack>
        )}
      </Modal>
    </Stack>
  )
}
