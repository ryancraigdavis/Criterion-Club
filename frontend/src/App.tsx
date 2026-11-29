import { useEffect } from 'react'
import { Link, Outlet, Route, Routes } from 'react-router'
import { usePoll } from './club/polls'
import { useScreenings } from './club/screenings'
import { useClubSession } from './club/session'
import { useSettings } from './club/settings'
import { useSite } from './club/site'
import { AdminPage } from './pages/AdminPage'
import { ClubPage } from './pages/ClubPage'
import { InvitePage } from './pages/InvitePage'
import { SiteHeader } from './ui/SiteHeader'

function NotFound() {
  return (
    <>
      <SiteHeader />
      <main className="page">
        <section className="notice">
          <h1 className="notice__title">Nothing here</h1>
          <p className="notice__detail">That page does not exist.</p>
          <Link className="button" to="/">
            Back to the club
          </Link>
        </section>
      </main>
    </>
  )
}

function refreshClub() {
  void useScreenings.getState().refresh()
  void usePoll.getState().refresh()
  void useSettings.getState().refresh()
}

function refreshWhenVisible() {
  return document.visibilityState === 'visible' ? refreshClub() : undefined
}

// An invite stands alone: it needs who you are, but not the schedule, the poll or the settings.
function ClubData() {
  useEffect(() => {
    refreshClub()
    document.addEventListener('visibilitychange', refreshWhenVisible)
    return () => document.removeEventListener('visibilitychange', refreshWhenVisible)
  }, [])
  return <Outlet />
}

export function App() {
  useEffect(() => {
    void useClubSession.getState().refresh()
    void useSite.getState().refresh()
  }, [])
  return (
    <Routes>
      <Route path="/i/:code" element={<InvitePage />} />
      <Route element={<ClubData />}>
        <Route path="/" element={<ClubPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
