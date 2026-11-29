import { postJson, sendJson } from '../api'
import { API_BASE } from '../config'
import type { Invite, InviteLink, InviteState } from './invite'
import type { InviteTheme } from './inviteTheme'
import { type RawScreening, toScreening } from './types'

interface RawInvite {
  screening: RawScreening
  state: InviteState
  theme: InviteTheme | null
}

interface RawLink {
  code: string
  url: string
  card_url: string | null
}

export function toLink(raw: RawLink): InviteLink {
  const cardUrl = raw.card_url === null ? null : `${API_BASE}${raw.card_url}`
  return { code: raw.code, url: raw.url, cardUrl }
}

export async function fetchInvite(code: string): Promise<Invite> {
  const body = await sendJson<RawInvite>(`/api/club/invites/${encodeURIComponent(code)}`)
  return { screening: toScreening(body.screening), state: body.state, theme: body.theme }
}

export async function openInvite(eventId: number): Promise<InviteLink> {
  const body = await postJson<{ invite: RawLink }>(`/api/club/admin/events/${eventId}/invite`)
  return toLink(body.invite)
}

export async function resetInvite(eventId: number): Promise<InviteLink> {
  const body = await postJson<{ invite: RawLink }>(`/api/club/admin/events/${eventId}/invite/reset`)
  return toLink(body.invite)
}
