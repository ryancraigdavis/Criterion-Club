import './club.css'
import { type FormEvent, useState } from 'react'
import {
  COMMENT_LIMITS,
  type Comment,
  type CommentDraft,
  type CommentField,
  commentPayload,
  commentProblems,
  commentWhen,
  emptyComment,
  type Wall,
} from './comment'
import { Field } from './Field'
import { failureText } from './failure'
import { sendComment } from './invites'
import { useNow } from './now'
import { useClubSession } from './session'

interface Props {
  code: string
  wall: Wall
  onPosted: (wall: Wall) => void
}

function Said({ comment, now }: { comment: Comment; now: Date }) {
  return (
    <li className="wall__item">
      <p className="wall__who">
        <strong>{comment.name}</strong>
        <time dateTime={comment.createdAt}>{commentWhen(comment.createdAt, now)}</time>
      </p>
      <p className="wall__body">{comment.body}</p>
    </li>
  )
}

function Comments({ comments }: { comments: Comment[] }) {
  const now = useNow()
  return comments.length === 0 ? (
    <p className="panel__detail">Nothing yet. Say something to get it started.</p>
  ) : (
    <ol className="wall__list">
      {comments.map((comment) => (
        <Said key={comment.id} comment={comment} now={now} />
      ))}
    </ol>
  )
}

interface FieldsProps {
  draft: CommentDraft
  shown: Partial<Record<CommentField, string>>
  memberName: string | null
  set: (patch: Partial<CommentDraft>) => void
}

function Name({ draft, shown, memberName, set }: FieldsProps) {
  return memberName !== null ? (
    <p className="club-form__hint">Posting as {memberName}.</p>
  ) : (
    <Field label="Your name" problem={shown.name}>
      {(id) => (
        <input
          id={id}
          className="field__input"
          autoComplete="name"
          maxLength={COMMENT_LIMITS.name}
          value={draft.name}
          onChange={(e) => set({ name: e.target.value })}
        />
      )}
    </Field>
  )
}

function CommentForm({ code, onPosted }: Omit<Props, 'wall'>) {
  const memberName = useClubSession((state) => state.session.name)
  const [draft, setDraft] = useState<CommentDraft>(emptyComment)
  const [checked, setChecked] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const problems = commentProblems(draft, memberName !== null)
  const shown = checked ? problems : {}
  const set = (patch: Partial<CommentDraft>) => setDraft((current) => ({ ...current, ...patch }))

  const send = async () => {
    setBusy(true)
    setFailure(null)
    try {
      onPosted(await sendComment(code, commentPayload(draft)))
      set({ body: '' })
      setChecked(false)
    } catch (error) {
      setFailure(failureText(error, 'post your comment'))
    } finally {
      setBusy(false)
    }
  }

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setChecked(true)
    return Object.keys(problems).length === 0 && !busy ? send() : undefined
  }

  return (
    <form className="club-form" onSubmit={submit} noValidate>
      <Field
        label="Leave a comment"
        hint="Visible to everyone with this link."
        problem={shown.body}
      >
        {(id) => (
          <textarea
            id={id}
            className="field__input"
            rows={2}
            value={draft.body}
            onChange={(e) => set({ body: e.target.value })}
          />
        )}
      </Field>
      <Name draft={draft} shown={shown} memberName={memberName} set={set} />
      {failure === null ? null : (
        <p className="club-form__problem" role="alert">
          {failure}
        </p>
      )}
      <button type="submit" className="button club-form__submit" disabled={busy}>
        {busy ? 'Posting…' : 'Post comment'}
      </button>
    </form>
  )
}

export function CommentWall({ code, wall, onPosted }: Props) {
  return (
    <section className="club-panel wall" aria-labelledby="invite-wall-title">
      <h2 id="invite-wall-title" className="sheet__title">
        Comments
      </h2>
      <Comments comments={wall.comments} />
      {wall.commenting ? (
        <CommentForm code={code} onPosted={onPosted} />
      ) : (
        <p className="panel__detail">Comments are closed.</p>
      )}
    </section>
  )
}
