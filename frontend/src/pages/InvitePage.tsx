import '../club/club.css'
import { type ReactNode, useCallback, useEffect, useLayoutEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api'
import { AddToCalendar } from '../club/AddToCalendar'
import { CommentWall } from '../club/CommentWall'
import { type Wall, wallShown } from '../club/comment'
import {
  afterReload,
  INVITE_KICKERS,
  INVITE_NOTES,
  type Invite,
  type InviteLead,
  type InviteLoad,
  inviteLead,
  loadFailure,
  withWall,
} from '../club/invite'
import { fetchInvite } from '../club/invites'
import { applyTheme, type InviteTheme, themeVars } from '../club/inviteTheme'
import { RsvpForm } from '../club/RsvpForm'
import { ScreeningCard } from '../club/ScreeningCard'
import { Trailer } from '../club/Trailer'
import { trailerEmbed } from '../club/trailer'
import { ClubMark } from '../ui/ClubMark'

const SITE_TITLE = 'Criterion Club'

function useInvite(code: string): [InviteLoad, () => void, (wall: Wall) => void] {
  const [load, setLoad] = useState<InviteLoad>({ status: 'loading' })
  const refresh = useCallback(() => {
    fetchInvite(code).then(
      (invite) => setLoad({ status: 'ready', invite }),
      (error: unknown) => {
        const failed = loadFailure(error instanceof ApiError ? error.status : null)
        setLoad((current) => afterReload(current, failed))
      },
    )
  }, [code])
  useEffect(() => {
    const whenVisible = () => (document.visibilityState === 'visible' ? refresh() : undefined)
    refresh()
    document.addEventListener('visibilitychange', whenVisible)
    return () => document.removeEventListener('visibilitychange', whenVisible)
  }, [refresh])
  const posted = useCallback((wall: Wall) => setLoad((current) => withWall(current, wall)), [])
  return [load, refresh, posted]
}

function usePageTitle(title: string | null) {
  useEffect(() => {
    document.title = title === null ? SITE_TITLE : `${title} · ${SITE_TITLE}`
    return () => {
      document.title = SITE_TITLE
    }
  }, [title])
}

function paintBrowserChrome(colour: string | undefined): () => void {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  const before = meta?.content ?? ''
  meta?.setAttribute('content', colour ?? before)
  return () => meta?.setAttribute('content', before)
}

// Set on <html>, not a wrapper: the roles resolve at :root, and the page edges and form controls
// take their colours from there. A layout effect, so the card is never drawn in the light look.
function usePosterTheme(theme: InviteTheme | null) {
  useLayoutEffect(() => {
    const vars = themeVars(theme)
    const unpaint = paintBrowserChrome(vars['--ground'])
    const undo = applyTheme(document.documentElement, vars)
    return () => {
      undo()
      unpaint()
    }
  }, [theme])
}

function Notice({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="club-gate">
      <h1 className="club-gate__title">{title}</h1>
      {children}
    </section>
  )
}

function Missing() {
  return (
    <Notice title="This invite isn’t available">
      <p className="club-gate__detail">
        The link may have been replaced. Ask whoever sent it for the new one.
      </p>
      <Link className="button" to="/">
        See what’s on at the club
      </Link>
    </Notice>
  )
}

function Failed({ onRetry }: { onRetry: () => void }) {
  return (
    <Notice title="Couldn’t reach the club">
      <p className="club-gate__detail">
        The invite didn’t load. Check your connection and try again.
      </p>
      <button type="button" className="button" onClick={onRetry}>
        Try again
      </button>
    </Notice>
  )
}

function Rsvp({ invite }: { invite: Invite }) {
  const { screening } = invite
  const embed = trailerEmbed(screening.trailerUrl)
  const [playing, setPlaying] = useState(false)
  return (
    <>
      <div className="club-actions">
        {embed === null ? null : (
          <button
            type="button"
            className="button button--ghost"
            aria-pressed={playing}
            onClick={() => setPlaying(!playing)}
          >
            {playing ? 'Hide trailer' : 'Watch trailer'}
          </button>
        )}
        <AddToCalendar screening={screening} />
      </div>
      {playing && embed !== null ? (
        <div className="invite__trailer">
          <Trailer embed={embed} title={screening.title} />
        </div>
      ) : null}
      <section className="club-panel" aria-labelledby="invite-rsvp-title">
        <h2 id="invite-rsvp-title" className="sheet__title">
          RSVP
        </h2>
        <RsvpForm screening={screening} />
      </section>
    </>
  )
}

function Over({ invite }: { invite: Invite }) {
  return (
    <>
      <p className="invite__note">{INVITE_NOTES[invite.state]}</p>
      <div className="club-actions">
        <Link className="button button--ghost" to="/">
          See what’s on at the club
        </Link>
      </div>
    </>
  )
}

interface InvitationProps {
  invite: Invite
  code: string
  onPosted: (wall: Wall) => void
}

function Invitation({ invite, code, onPosted }: InvitationProps) {
  const kicker = INVITE_KICKERS[invite.state]
  return (
    <>
      <h1 className="visually-hidden">
        {kicker}: {invite.screening.title}
      </h1>
      <ScreeningCard screening={invite.screening} kicker={kicker} />
      {invite.state === 'open' ? <Rsvp invite={invite} /> : <Over invite={invite} />}
      {wallShown(invite.wall) ? (
        <CommentWall code={code} wall={invite.wall} onPosted={onPosted} />
      ) : null}
    </>
  )
}

interface LeadProps {
  load: InviteLoad
  code: string
  onRetry: () => void
  onPosted: (wall: Wall) => void
}

function Lead({ load, code, onRetry, onPosted }: LeadProps) {
  const invitation = () =>
    load.status === 'ready' ? (
      <Invitation invite={load.invite} code={code} onPosted={onPosted} />
    ) : null
  const views: Record<InviteLead, () => ReactNode> = {
    loading: () => <div className="reel club-page__loading" role="status" aria-label="Loading" />,
    missing: () => <Missing />,
    failed: () => <Failed onRetry={onRetry} />,
    open: invitation,
    past: invitation,
    cancelled: invitation,
  }
  return views[inviteLead(load)]()
}

export function InvitePage() {
  const { code = '' } = useParams()
  const [load, refresh, posted] = useInvite(code)
  usePageTitle(load.status === 'ready' ? load.invite.screening.title : null)
  usePosterTheme(load.status === 'ready' ? load.invite.theme : null)
  return (
    <main className="club-page invite">
      <Link className="brand invite__brand" to="/">
        <ClubMark size={32} />
        <span className="brand__name">{SITE_TITLE}</span>
      </Link>
      <Lead load={load} code={code} onRetry={refresh} onPosted={posted} />
    </main>
  )
}
