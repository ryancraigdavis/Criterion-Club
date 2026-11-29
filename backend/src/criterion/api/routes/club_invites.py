import asyncio
import sqlite3
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from criterion.api.deps import conn_of, require_admin, require_same_site, settings_of, site_url
from criterion.club import card, events, invites, palette
from criterion.db import club_repo, invite_repo

router = APIRouter(tags=["club-invites"])


def _existing(request: Request, event_id: int) -> sqlite3.Row:
    row = club_repo.get_event(conn_of(request), event_id)
    if row is None:
        raise HTTPException(404, "no such screening")
    return row


def _state(row: sqlite3.Row | None) -> str:
    return invites.state_of(row, events.cutoff(datetime.now(UTC)))


async def _described(request: Request, event: sqlite3.Row, code: str) -> dict:
    settings = settings_of(request)
    name = await asyncio.to_thread(
        card.ensure_card, settings.data_dir, event, settings.zone, _state(event)
    )
    return {"invite": invites.admin(code, site_url(request), card.card_url(name) if name else None)}


@router.get("/club/invites/{code}")
async def invite(request: Request, code: str) -> dict:
    row = invite_repo.event_for_code(conn_of(request), code)
    state = _state(row)
    if state == invites.HIDDEN:
        raise HTTPException(404, "no such invite")
    data_dir = settings_of(request).data_dir
    theme = await asyncio.to_thread(palette.theme_for, data_dir, row["art_version"])
    return invites.public(row, state, theme)


@router.post("/club/admin/events/{event_id}/invite")
async def open_invite(request: Request, event_id: int) -> dict:
    require_same_site(request)
    require_admin(request)
    event = _existing(request, event_id)
    row = invite_repo.ensure_invite(conn_of(request), event_id, invites.new_code())
    return await _described(request, event, row["code"])


@router.post("/club/admin/events/{event_id}/invite/reset")
async def reset_invite(request: Request, event_id: int) -> dict:
    require_same_site(request)
    require_admin(request)
    event = _existing(request, event_id)
    row = invite_repo.replace_invite(conn_of(request), event_id, invites.new_code())
    return await _described(request, event, row["code"])
