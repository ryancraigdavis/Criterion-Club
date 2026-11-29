import asyncio
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path

import structlog
from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from criterion.api.deps import (
    client_address,
    conn_of,
    require_same_site,
    session_of,
    settings_of,
    site_url,
    throttle_of,
)
from criterion.club import art, calendar, card, events, invites, preview, sessions
from criterion.club.throttle import TooManyAttempts
from criterion.db import club_repo, invite_repo
from criterion.emby.auth import EmbyUnavailable, InvalidLogin
from criterion.emby.models import EmbyUser

router = APIRouter(tags=["club"])
log = structlog.get_logger()


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(default="", max_length=512)


def _describe(request: Request, session: sessions.Session | None) -> dict:
    admins = settings_of(request).club_admin_names
    return {
        "name": session.name if session else None,
        "admin": sessions.is_admin(session, admins),
    }


def _throttle_keys(request: Request, username: str) -> list[str]:
    return [f"ip:{client_address(request)}", f"user:{username.strip().casefold()}"]


async def _verify(request: Request, credentials: Credentials) -> EmbyUser:
    throttle = throttle_of(request)
    keys = _throttle_keys(request, credentials.username)
    now = time.time()
    try:
        throttle.check(keys, now)
        user = await request.app.state.emby.authenticate(
            credentials.username.strip(), credentials.password
        )
    except TooManyAttempts as error:
        log.warning("throttled", keys=keys, path=request.url.path)
        raise HTTPException(429, "too many sign-in attempts, try again in a few minutes") from error
    except InvalidLogin as error:
        log.info("sign_in_refused", username=credentials.username.strip())
        throttle.record(keys, now)
        raise HTTPException(401, "invalid username or password") from error
    except EmbyUnavailable as error:
        log.warning("sign_in_emby_unavailable", error=str(error))
        raise HTTPException(502, "the emby server did not answer") from error
    throttle.clear(keys)
    log.info("signed_in", name=user.name)
    return user


@router.post("/club/login")
async def login(request: Request, response: Response, credentials: Credentials) -> dict:
    require_same_site(request)
    settings = settings_of(request)
    if not settings.session_secret:
        raise HTTPException(503, "sign-in is not configured")
    user = await _verify(request, credentials)
    token = sessions.issue(user.id, user.name, settings.session_secret, time.time())
    response.set_cookie(
        sessions.COOKIE,
        token,
        max_age=sessions.TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )
    return _describe(request, sessions.read(token, settings.session_secret, time.time()))


@router.post("/club/logout")
async def logout(request: Request, response: Response) -> dict:
    require_same_site(request)
    response.delete_cookie(sessions.COOKIE, path="/")
    return {"name": None, "admin": False}


@router.get("/club/me")
async def me(request: Request) -> dict:
    return _describe(request, session_of(request))


@router.get("/club/next")
async def next_screening(request: Request) -> dict:
    rows = club_repo.upcoming_events(conn_of(request), events.cutoff(datetime.now(UTC)), 1)
    return {"screening": next((events.public(row) for row in rows), None)}


@router.get("/club/schedule")
async def schedule(request: Request, limit: int = Query(default=4, ge=1, le=12)) -> dict:
    rows = club_repo.upcoming_events(conn_of(request), events.cutoff(datetime.now(UTC)), limit)
    return {"screenings": [events.public(row) for row in rows]}


@router.get("/club/past")
async def past(request: Request, limit: int = Query(default=24, ge=1, le=60)) -> dict:
    rows = club_repo.past_events(conn_of(request), events.cutoff(datetime.now(UTC)), limit)
    return {"screenings": [events.past(row) for row in rows]}


def _published(request: Request, event_id: int) -> sqlite3.Row:
    row = club_repo.get_event(conn_of(request), event_id)
    if row is None or row["status"] != "published":
        raise HTTPException(404, "no such screening")
    return row


@router.get("/club/screenings/{event_id}/calendar.ics")
async def screening_calendar(request: Request, event_id: int) -> Response:
    row = _published(request, event_id)
    return Response(
        calendar.event(row, site_url(request), datetime.now(UTC)),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="criterion-club-{event_id}.ics"',
            "Cache-Control": "no-cache",
        },
    )


async def _preview_image(data_dir: Path, version: str | None) -> dict:
    ready = await asyncio.to_thread(art.ensure_preview, data_dir, version) if version else False
    return {"path": art.preview_url(version)} if ready else preview.CARD


# nginx sets this on every /api/ request; inside the page's server-side include it is the address
# the visitor actually asked for, which is the only way this handler learns it is an invite.
ORIGINAL_URI = "x-original-uri"


def _invited(request: Request, since: str) -> tuple[sqlite3.Row, str, str] | None:
    code = invites.code_in(request.headers.get(ORIGINAL_URI, ""))
    row = invite_repo.event_for_code(conn_of(request), code) if code else None
    state = invites.state_of(row, since)
    return None if state == invites.HIDDEN else (row, state, code)


async def _invite_preview(request: Request, row: sqlite3.Row, state: str, code: str) -> dict:
    settings = settings_of(request)
    name = await asyncio.to_thread(card.ensure_card, settings.data_dir, row, settings.zone, state)
    plain = None if name else await _preview_image(settings.data_dir, row["art_version"])
    image = plain or card.card_image(name)
    return preview.for_invite(row, settings.zone, image, state, invites.path_of(code))


async def _next_preview(request: Request, since: str) -> dict:
    settings = settings_of(request)
    row = next(iter(club_repo.upcoming_events(conn_of(request), since, 1)), None)
    image = await _preview_image(settings.data_dir, row["art_version"] if row else None)
    return preview.for_screening(row, settings.zone, image) if row else preview.DEFAULT


async def _shown(request: Request) -> dict:
    since = events.cutoff(datetime.now(UTC))
    invited = _invited(request, since)
    return await (_invite_preview(request, *invited) if invited else _next_preview(request, since))


# nginx pastes whatever this answers into the page's <head>, error bodies included, so it never
# fails: anything unexpected becomes the plain club card.
async def _safely_shown(request: Request) -> dict:
    try:
        shown = await _shown(request)
    except Exception as error:
        log.error("link_preview_failed", exc_info=error)
        shown = preview.DEFAULT
    return shown


@router.get("/club/og")
async def link_preview(request: Request) -> Response:
    return Response(
        preview.meta_tags(await _safely_shown(request), site_url(request)),
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "no-cache"},
    )
