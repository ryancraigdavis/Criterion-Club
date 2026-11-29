import { describe, expect, it } from 'vitest'
import {
  COMMENT_LIMITS,
  type CommentDraft,
  commentPayload,
  commentProblems,
  commentWhen,
  emptyComment,
  toAdminComment,
  toComment,
  toWall,
  wallShown,
} from './comment'

const ZONE = 'America/Chicago'
const NOW = new Date('2026-09-25T02:00:00+00:00')
const RAW = { id: 3, name: 'Eli', body: 'See you there', created_at: '2026-09-24T18:30:00+00:00' }
const COMMENT = { id: 3, name: 'Eli', body: 'See you there', createdAt: RAW.created_at }

const draft = (overrides: Partial<CommentDraft> = {}): CommentDraft => ({
  ...emptyComment(),
  ...overrides,
})

describe('commentProblems', () => {
  it.each([
    ['a signed-out comment with a name', draft({ name: 'Eli', body: 'Hello' }), false, {}],
    ['a signed-in comment without one', draft({ body: 'Hello' }), true, {}],
    ['signed out without a name', draft({ body: 'Hello' }), false, { name: 'Tell us your name.' }],
    [
      'a name that is only spaces',
      draft({ name: '   ', body: 'Hello' }),
      false,
      { name: 'Tell us your name.' },
    ],
    [
      'a name that is too long',
      draft({ name: 'x'.repeat(COMMENT_LIMITS.name + 1), body: 'Hello' }),
      false,
      { name: 'That name is too long.' },
    ],
    [
      'nothing said',
      draft({ name: 'Eli', body: '  \n ' }),
      false,
      { body: 'Say something first.' },
    ],
    [
      'too much said',
      draft({ name: 'Eli', body: 'x'.repeat(COMMENT_LIMITS.body + 1) }),
      false,
      { body: `Keep it under ${COMMENT_LIMITS.body} characters.` },
    ],
    [
      'nothing filled in at all',
      draft(),
      false,
      { name: 'Tell us your name.', body: 'Say something first.' },
    ],
  ] as const)('%s', (_name, given, signedIn, expected) => {
    expect(commentProblems(given, signedIn)).toEqual(expected)
  })

  it('allows a body exactly at the limit', () => {
    const full = draft({ name: 'Eli', body: 'x'.repeat(COMMENT_LIMITS.body) })
    expect(commentProblems(full, false)).toEqual({})
  })
})

describe('commentPayload', () => {
  it('trims what was typed', () => {
    expect(commentPayload(draft({ name: ' Eli ', body: '\n Hello \n' }))).toEqual({
      name: 'Eli',
      body: 'Hello',
    })
  })
})

describe('commentWhen', () => {
  it.each([
    ['earlier today shows the time', '2026-09-24T18:30:00+00:00', '1:30 PM'],
    ['yesterday shows the date', '2026-09-23T18:30:00+00:00', 'Sep 23'],
    ['last week shows the date', '2026-09-17T02:00:00+00:00', 'Sep 16'],
  ] as const)('%s', (_name, iso, expected) => {
    expect(commentWhen(iso, NOW, ZONE)).toBe(expected)
  })
})

describe('conversions', () => {
  it('reads a public comment', () => {
    expect(toComment(RAW)).toEqual(COMMENT)
  })

  it.each([
    ['a typed name', { ...RAW, signed_in: false }, false],
    ['an account', { ...RAW, signed_in: true }, true],
    ['a public row, which never says', RAW, false],
  ] as const)('reads %s for an admin', (_name, raw, signedIn) => {
    expect(toAdminComment(raw)).toEqual({ ...COMMENT, signedIn })
  })

  it('reads a wall', () => {
    expect(toWall({ comments: [RAW], commenting: false })).toEqual({
      comments: [COMMENT],
      commenting: false,
    })
  })
})

describe('wallShown', () => {
  it.each([
    ['an open wall with nothing on it', { comments: [], commenting: true }, true],
    ['a closed wall with comments', { comments: [COMMENT], commenting: false }, true],
    ['a closed, empty wall', { comments: [], commenting: false }, false],
  ] as const)('%s', (_name, wall, expected) => {
    expect(wallShown({ ...wall, comments: [...wall.comments] })).toBe(expected)
  })
})
