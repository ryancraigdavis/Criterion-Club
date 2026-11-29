import { postJson, sendJson } from '../api'
import type { Invite, InviteLink, InviteState } from './invite'
import { type RawScreening, toScreening } from './types'

export async function fetchInvite(code: string): Promise<Invite> {
  const body = await sendJson<{ screening: RawScreening; state: InviteState }>(
    `/api/club/invites/${encodeURIComponent(code)}`,
  )
  return { screening: toScreening(body.screening), state: body.state }
}

export async function openInvite(eventId: number): Promise<InviteLink> {
  return (await postJson<{ invite: InviteLink }>(`/api/club/admin/events/${eventId}/invite`)).invite
}

export async function resetInvite(eventId: number): Promise<InviteLink> {
  return (await postJson<{ invite: InviteLink }>(`/api/club/admin/events/${eventId}/invite/reset`))
    .invite
}
