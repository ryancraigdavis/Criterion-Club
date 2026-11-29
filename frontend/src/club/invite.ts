import type { Wall } from './comment'
import { screeningDate, screeningTime } from './format'
import type { InviteTheme } from './inviteTheme'
import type { Screening, ScreeningStatus } from './types'

export type InviteState = 'open' | 'past' | 'cancelled'

export interface Invite {
  screening: Screening
  state: InviteState
  theme: InviteTheme | null
  wall: Wall
}

export interface InviteLink {
  code: string
  url: string
  cardUrl: string | null
}

export type InviteLoad =
  | { status: 'loading' }
  | { status: 'missing' }
  | { status: 'failed' }
  | { status: 'ready'; invite: Invite }

export type InviteLead = 'loading' | 'missing' | 'failed' | InviteState

const NOT_FOUND = 404

export const INVITE_KICKERS: Record<InviteState, string> = {
  open: 'You’re invited',
  past: 'We watched',
  cancelled: 'Cancelled',
}

export const INVITE_NOTES: Record<InviteState, string | null> = {
  open: null,
  past: 'This screening has already happened.',
  cancelled: 'This screening was called off.',
}

export const LINK_NOTES: Record<ScreeningStatus, string | null> = {
  draft: 'The link starts working once this screening is published.',
  published: null,
  cancelled: 'The link now tells people this screening was called off.',
}

export function inviteLead(load: InviteLoad): InviteLead {
  return load.status === 'ready' ? load.invite.state : load.status
}

export function loadFailure(status: number | null): InviteLoad {
  return { status: status === NOT_FOUND ? 'missing' : 'failed' }
}

export function afterReload(current: InviteLoad, failed: InviteLoad): InviteLoad {
  return current.status === 'ready' && failed.status === 'failed' ? current : failed
}

export function withWall(load: InviteLoad, wall: Wall): InviteLoad {
  return load.status === 'ready' ? { ...load, invite: { ...load.invite, wall } } : load
}

function filmName(screening: Screening): string {
  return screening.year === null ? screening.title : `${screening.title} (${screening.year})`
}

// Ends with the link and nothing after it: message apps only unfurl a link at the end of a text.
export function inviteMessage(screening: Screening, url: string, timeZone?: string): string {
  const when = `${screeningDate(screening.startsAt, timeZone)} at ${screeningTime(screening.startsAt, timeZone)}`
  const details = [when, screening.location].filter(Boolean).join(' · ')
  return [`Criterion Club: ${filmName(screening)}`, details, `RSVP: ${url}`].join('\n')
}

export interface ShareWays {
  copy: boolean
  share: boolean
}

export function shareWays(device: { clipboard?: unknown; share?: unknown }): ShareWays {
  return { copy: Boolean(device.clipboard), share: typeof device.share === 'function' }
}

export function shareCancelled(error: unknown): boolean {
  return (error as { name?: unknown } | null)?.name === 'AbortError'
}
