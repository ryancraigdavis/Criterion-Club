import { useCallback, useEffect, useState } from 'react'
import { type AdminComment, commentWhen } from '../comment'
import { Field } from '../Field'
import { type Run, useFailure } from '../failure'
import { type InviteLink, inviteMessage, LINK_NOTES, shareCancelled, shareWays } from '../invite'
import { fetchComments, openInvite, removeComment, resetInvite } from '../invites'
import { useNow } from '../now'
import type { AdminScreening } from '../types'
import { SignedInMark } from './SignedInMark'

interface LinkProps {
  screening: AdminScreening
  link: InviteLink
  run: Run
  onReset: (link: InviteLink) => void
}

function share(text: string): Promise<void> {
  return navigator
    .share({ text })
    .catch((error: unknown) => (shareCancelled(error) ? undefined : Promise.reject(error)))
}

function ShareCard({ url, eventId }: { url: string | null; eventId: number }) {
  return url === null ? null : (
    <figure className="invite-panel__card">
      <img
        className="invite-panel__picture"
        src={url}
        alt="What phones show with the link"
        width={1200}
        height={630}
      />
      <figcaption className="invite-panel__caption">
        <a
          className="chip invite-panel__save"
          href={url}
          download={`criterion-club-invite-${eventId}.jpg`}
        >
          Save image
        </a>
        <span>Attach it to the text if a phone doesn’t show the link’s preview.</span>
      </figcaption>
    </figure>
  )
}

function InviteActions({ screening, link, run, onReset }: LinkProps) {
  const [copied, setCopied] = useState(false)
  const ways = shareWays(navigator)
  const message = inviteMessage(screening, link.url)
  const copy = () =>
    void run(() => navigator.clipboard.writeText(message), 'copy the message').then(setCopied)
  const reset = () =>
    window.confirm('Replace the link? The one already sent will stop working.')
      ? void run(() => resetInvite(screening.id).then(onReset), 'replace the link')
      : undefined
  return (
    <>
      <Field
        label="Message for the group text"
        hint="The link goes last so phones show its preview."
      >
        {(id) => (
          <textarea
            id={id}
            className="field__input"
            rows={3}
            readOnly
            value={message}
            onFocus={(event) => event.target.select()}
          />
        )}
      </Field>
      <div className="account__actions">
        {ways.copy ? (
          <button type="button" className="button" onClick={copy}>
            Copy message
          </button>
        ) : null}
        {ways.share ? (
          <button
            type="button"
            className="button button--ghost"
            onClick={() => void run(() => share(message), 'share the invite')}
          >
            Share…
          </button>
        ) : null}
        <a className="button button--ghost" href={link.url} target="_blank" rel="noopener">
          Open the invite
        </a>
        <button type="button" className="chip" onClick={reset}>
          Replace link
        </button>
      </div>
      <p className="panel__detail" role="status">
        {copied ? 'Copied. Paste it into the group text.' : ''}
      </p>
      <ShareCard url={link.cardUrl} eventId={screening.id} />
    </>
  )
}

function Moderation({ eventId }: { eventId: number }) {
  const [comments, setComments] = useState<AdminComment[] | null>(null)
  const [failure, run] = useFailure()
  const now = useNow()

  const load = useCallback(() => {
    void run(() => fetchComments(eventId).then(setComments), 'load the comments')
  }, [eventId, run])

  useEffect(load, [load])

  const remove = (comment: AdminComment) =>
    window.confirm(`Remove ${comment.name}’s comment?`)
      ? void run(() => removeComment(comment.id), 'remove the comment').then((ok) =>
          ok ? load() : undefined,
        )
      : undefined

  return (
    <div className="invite-panel__wall">
      <p className="guests__totals">Comments on the invite</p>
      {failure === null ? null : <p className="club-form__problem">{failure}</p>}
      {comments?.length === 0 ? <p className="panel__detail">No comments yet.</p> : null}
      <ul className="wall__list">
        {(comments ?? []).map((comment) => (
          <li key={comment.id} className="wall__item wall__item--moderated">
            <div>
              <p className="wall__who">
                <strong>
                  {comment.name}
                  <SignedInMark signedIn={comment.signedIn} />
                </strong>
                <time dateTime={comment.createdAt}>{commentWhen(comment.createdAt, now)}</time>
              </p>
              <p className="wall__body">{comment.body}</p>
            </div>
            <button type="button" className="chip" onClick={() => remove(comment)}>
              Remove
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function InvitePanel({ screening }: { screening: AdminScreening }) {
  const [link, setLink] = useState<InviteLink | null>(null)
  const [failure, run] = useFailure()
  const note = LINK_NOTES[screening.status]

  useEffect(() => {
    void run(() => openInvite(screening.id).then(setLink), 'open the invite')
  }, [screening.id, run])

  return (
    <div className="guests invite-panel">
      {failure === null ? null : <p className="club-form__problem">{failure}</p>}
      {note === null ? null : <p className="panel__detail">{note}</p>}
      {link === null ? null : (
        <InviteActions
          key={link.code}
          screening={screening}
          link={link}
          run={run}
          onReset={setLink}
        />
      )}
      <Moderation eventId={screening.id} />
    </div>
  )
}
