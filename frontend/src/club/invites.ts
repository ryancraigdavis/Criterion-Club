import { postJson, sendJson } from '../api'
import { API_BASE } from '../config'
import {
  type AdminComment,
  type CommentDraft,
  type RawComment,
  type RawWall,
  toAdminComment,
  toWall,
  type Wall,
} from './comment'
import type { Invite, InviteLink, InviteState } from './invite'
import type { InviteTheme } from './inviteTheme'
import { type RawScreening, toScreening } from './types'

interface RawInvite extends RawWall {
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
  return {
    screening: toScreening(body.screening),
    state: body.state,
    theme: body.theme,
    wall: toWall(body),
  }
}

export async function sendComment(code: string, payload: CommentDraft): Promise<Wall> {
  const path = `/api/club/invites/${encodeURIComponent(code)}/comments`
  return toWall(await postJson<RawWall>(path, payload))
}

export async function fetchComments(eventId: number): Promise<AdminComment[]> {
  const body = await sendJson<{ comments: RawComment[] }>(
    `/api/club/admin/events/${eventId}/comments`,
  )
  return body.comments.map(toAdminComment)
}

export async function removeComment(id: number): Promise<void> {
  await postJson(`/api/club/admin/comments/${id}/delete`)
}

export async function openInvite(eventId: number): Promise<InviteLink> {
  const body = await postJson<{ invite: RawLink }>(`/api/club/admin/events/${eventId}/invite`)
  return toLink(body.invite)
}

export async function resetInvite(eventId: number): Promise<InviteLink> {
  const body = await postJson<{ invite: RawLink }>(`/api/club/admin/events/${eventId}/invite/reset`)
  return toLink(body.invite)
}
