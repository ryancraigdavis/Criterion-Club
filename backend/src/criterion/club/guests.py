from criterion.club import sessions

COOKIE = "club_guest"
TTL_SECONDS = 180 * 24 * 3600


# Anyone can RSVP under any name, so a guest token must never validate as a session: it is signed
# with its own key.
def _secret(session_secret: str) -> str:
    return f"{session_secret}:guest" if session_secret else ""


def issue(person: str, session_secret: str, now: float) -> str:
    return sessions.issue(person, "", _secret(session_secret), now, TTL_SECONDS)


def person_of(token: str, session_secret: str, now: float) -> str | None:
    try:
        person = sessions.read(token, _secret(session_secret), now).uid
    except ValueError:
        person = None
    return person
