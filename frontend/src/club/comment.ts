import { dayMonth, daysUntil, screeningTime } from './format'

export interface Comment {
  id: number
  name: string
  body: string
  createdAt: string
}

export interface AdminComment extends Comment {
  signedIn: boolean
}

export interface RawComment {
  id: number
  name: string
  body: string
  created_at: string
  signed_in?: boolean
}

export interface Wall {
  comments: Comment[]
  commenting: boolean
}

export interface RawWall {
  comments: RawComment[]
  commenting: boolean
}

export interface CommentDraft {
  name: string
  body: string
}

export type CommentField = 'name' | 'body'

export const COMMENT_LIMITS = { name: 80, body: 500 } as const

export function toComment(raw: RawComment): Comment {
  return { id: raw.id, name: raw.name, body: raw.body, createdAt: raw.created_at }
}

export function toAdminComment(raw: RawComment): AdminComment {
  return { ...toComment(raw), signedIn: raw.signed_in === true }
}

export function toWall(raw: RawWall): Wall {
  return { comments: raw.comments.map(toComment), commenting: raw.commenting }
}

export function emptyComment(): CommentDraft {
  return { name: '', body: '' }
}

export function commentProblems(
  draft: CommentDraft,
  signedIn: boolean,
): Partial<Record<CommentField, string>> {
  const checks: [CommentField, boolean, string][] = [
    ['name', !signedIn && draft.name.trim() === '', 'Tell us your name.'],
    ['name', draft.name.trim().length > COMMENT_LIMITS.name, 'That name is too long.'],
    ['body', draft.body.trim() === '', 'Say something first.'],
    [
      'body',
      draft.body.trim().length > COMMENT_LIMITS.body,
      `Keep it under ${COMMENT_LIMITS.body} characters.`,
    ],
  ]
  return Object.fromEntries(
    checks
      .filter(([, failed]) => failed)
      .reverse()
      .map(([field, , text]) => [field, text]),
  )
}

export function commentPayload(draft: CommentDraft): CommentDraft {
  return { name: draft.name.trim(), body: draft.body.trim() }
}

export function commentWhen(iso: string, now: Date, timeZone?: string): string {
  const today = daysUntil(iso, now, timeZone) === 0
  return today ? screeningTime(iso, timeZone) : dayMonth(iso, timeZone)
}

// A closed wall with nothing on it is not worth a heading.
export function wallShown(wall: Wall): boolean {
  return wall.commenting || wall.comments.length > 0
}
