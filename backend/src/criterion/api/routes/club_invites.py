from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from criterion.api.deps import conn_of, require_admin, require_same_site, site_url
from criterion.club import events, invites
from criterion.db import club_repo, invite_repo

router = APIRouter(tags=["club-invites"])


def _existing(request: Request, event_id: int) -> None:
    if club_repo.get_event(conn_of(request), event_id) is None:
        raise HTTPException(404, "no such screening")


@router.get("/club/invites/{code}")
async def invite(request: Request, code: str) -> dict:
    row = invite_repo.event_for_code(conn_of(request), code)
    state = invites.state_of(row, events.cutoff(datetime.now(UTC)))
    if state == invites.HIDDEN:
        raise HTTPException(404, "no such invite")
    return invites.public(row, state)


@router.post("/club/admin/events/{event_id}/invite")
async def open_invite(request: Request, event_id: int) -> dict:
    require_same_site(request)
    require_admin(request)
    _existing(request, event_id)
    row = invite_repo.ensure_invite(conn_of(request), event_id, invites.new_code())
    return {"invite": invites.admin(row["code"], site_url(request))}


@router.post("/club/admin/events/{event_id}/invite/reset")
async def reset_invite(request: Request, event_id: int) -> dict:
    require_same_site(request)
    require_admin(request)
    _existing(request, event_id)
    row = invite_repo.replace_invite(conn_of(request), event_id, invites.new_code())
    return {"invite": invites.admin(row["code"], site_url(request))}
