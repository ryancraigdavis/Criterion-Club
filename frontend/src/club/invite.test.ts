import { describe, expect, it } from 'vitest'
import {
  afterReload,
  type Invite,
  type InviteLoad,
  inviteLead,
  inviteMessage,
  loadFailure,
  shareCancelled,
  shareWays,
  withWall,
} from './invite'
import type { Screening } from './types'

const SAMURAI: Screening = {
  id: 7,
  title: 'Seven Samurai',
  year: 1954,
  startsAt: '2026-09-25T02:00:00+00:00',
  location: 'The basement',
  message: 'Bring a cushion.',
  description: null,
  itemId: '42',
  posterUrl: null,
  thumbUrl: null,
  trailerUrl: null,
  runtimeMin: 207,
}
const URL = 'https://club.example.com/i/abcdefgh23'
const ZONE = 'America/Chicago'
const WALL = { comments: [], commenting: true }
const OPEN: Invite = { screening: SAMURAI, state: 'open', theme: null, wall: WALL }
const READY: InviteLoad = { status: 'ready', invite: OPEN }

const ready = (state: Invite['state']): InviteLoad => ({
  status: 'ready',
  invite: { screening: SAMURAI, state, theme: null, wall: WALL },
})

describe('inviteMessage', () => {
  it.each([
    [
      'a film with a year and a place',
      SAMURAI,
      `Criterion Club: Seven Samurai (1954)\nThursday, September 24 at 9:00 PM · The basement\nRSVP: ${URL}`,
    ],
    [
      'a typed-in film with neither',
      { ...SAMURAI, year: null, location: null },
      `Criterion Club: Seven Samurai\nThursday, September 24 at 9:00 PM\nRSVP: ${URL}`,
    ],
  ] as const)('%s', (_name, screening, expected) => {
    expect(inviteMessage(screening, URL, ZONE)).toBe(expected)
  })

  it('ends with the link so message apps unfurl it', () => {
    expect(inviteMessage(SAMURAI, URL, ZONE).endsWith(URL)).toBe(true)
  })
})

describe('inviteLead', () => {
  it.each([
    ['still loading', { status: 'loading' }, 'loading'],
    ['a link that leads nowhere', { status: 'missing' }, 'missing'],
    ['a failed load', { status: 'failed' }, 'failed'],
    ['an open invite', ready('open'), 'open'],
    ['a finished screening', ready('past'), 'past'],
    ['a cancelled screening', ready('cancelled'), 'cancelled'],
  ] as const)('%s', (_name, load, expected) => {
    expect(inviteLead(load)).toBe(expected)
  })
})

describe('loadFailure', () => {
  it.each([
    ['not found', 404, 'missing'],
    ['a server error', 500, 'failed'],
    ['no answer at all', null, 'failed'],
  ] as const)('%s', (_name, status, expected) => {
    expect(loadFailure(status)).toEqual({ status: expected })
  })
})

describe('afterReload', () => {
  it.each([
    ['keeps the invite when a re-fetch fails', READY, { status: 'failed' }, READY],
    ['drops it when the link has gone', READY, { status: 'missing' }, { status: 'missing' }],
    ['shows a first failure', { status: 'loading' }, { status: 'failed' }, { status: 'failed' }],
  ] as const)('%s', (_name, current, failed, expected) => {
    expect(afterReload(current, failed)).toEqual(expected)
  })
})

describe('withWall', () => {
  const said = {
    comments: [{ id: 1, name: 'Eli', body: 'Hello', createdAt: '2026-09-24T18:30:00+00:00' }],
    commenting: true,
  }

  it('puts the fresh wall on a loaded invite and leaves the rest alone', () => {
    const next = withWall(READY, said)
    expect(next).toEqual({ status: 'ready', invite: { ...OPEN, wall: said } })
    expect(OPEN.wall).toBe(WALL)
  })

  it('has nothing to change before the invite has loaded', () => {
    expect(withWall({ status: 'loading' }, said)).toEqual({ status: 'loading' })
  })
})

describe('shareWays', () => {
  it.each([
    ['a phone', { clipboard: {}, share: () => undefined }, { copy: true, share: true }],
    ['a desktop browser', { clipboard: {} }, { copy: true, share: false }],
    ['plain http, where neither exists', {}, { copy: false, share: false }],
  ] as const)('%s', (_name, device, expected) => {
    expect(shareWays(device)).toEqual(expected)
  })
})

describe('shareCancelled', () => {
  it.each([
    [
      'closing the share sheet',
      Object.assign(new Error('cancelled'), { name: 'AbortError' }),
      true,
    ],
    ['a real failure', new Error('not allowed'), false],
    ['nothing', null, false],
  ] as const)('%s', (_name, error, expected) => {
    expect(shareCancelled(error)).toBe(expected)
  })
})
