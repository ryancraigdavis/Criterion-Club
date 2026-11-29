import asyncio
import sqlite3
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from criterion.api.deps import (
    conn_of,
    limit_posts,
    member_name,
    require_admin,
    require_same_site,
    session_of,
    settings_of,
    site_url,
)
from criterion.club import card, events, invites, palette
from criterion.db import club_repo, invite_repo

router = APIRouter(tags=["club-invites"])


class CommentIn(BaseModel):
    name: str = Field(default="", max_length=80)
    body: str = Field(max_length=500)


def _existing(request: Request, event_id: int) -> sqlite3.Row:
    row = club_repo.get_event(conn_of(request), event_id)
    if row is None:
        raise HTTPException(404, "no such screening")
    return row


def _state(row: sqlite3.Row | None) -> str:
    return invites.state_of(row, events.cutoff(datetime.now(UTC)))


def _invited(request: Request, code: str) -> tuple[sqlite3.Row, str]:
    row = invite_repo.event_for_code(conn_of(request), code)
    state = _state(row)
    if state == invites.HIDDEN:
        raise HTTPException(404, "no such invite")
    return row, state


def _wall(request: Request, row: sqlite3.Row) -> dict:
    rows = invite_repo.list_comments(conn_of(request), row["id"])
    return invites.wall(rows, invites.commenting(row, datetime.now(UTC)))


def _taking_comments(row: sqlite3.Row) -> None:
    if not invites.commenting(row, datetime.now(UTC)):
        raise HTTPException(403, "this wall is closed")


def _said(body: str) -> str:
    text = body.strip()
    if not text:
        raise HTTPException(422, "say something first")
    return text


async def _described(request: Request, event: sqlite3.Row, code: str) -> dict:
    settings = settings_of(request)
    name = await asyncio.to_thread(
        card.ensure_card, settings.data_dir, event, settings.zone, _state(event)
    )
    return {"invite": invites.admin(code, site_url(request), card.card_url(name) if name else None)}


@router.get("/club/invites/{code}")
async def invite(request: Request, code: str) -> dict:
    row, state = _invited(request, code)
    data_dir = settings_of(request).data_dir
    theme = await asyncio.to_thread(palette.theme_for, data_dir, row["art_version"])
    return {**invites.public(row, state, theme), **_wall(request, row)}


@router.post("/club/invites/{code}/comments", status_code=201)
async def post_comment(request: Request, code: str, body: CommentIn) -> dict:
    require_same_site(request)
    row, _ = _invited(request, code)
    _taking_comments(row)
    session = session_of(request)
    fields = {
        "event_id": row["id"],
        "name": member_name(session, body.name),
        "emby_user_id": session.uid if session else None,
        "body": _said(body.body),
    }
    limit_posts(request)
    if not invite_repo.insert_comment(conn_of(request), fields, invites.COMMENT_CAP):
        raise HTTPException(409, "this wall is full")
    return _wall(request, row)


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


@router.get("/club/admin/events/{event_id}/comments")
async def screening_comments(request: Request, event_id: int) -> dict:
    require_admin(request)
    _existing(request, event_id)
    rows = invite_repo.list_comments(conn_of(request), event_id)
    return {"comments": [invites.admin_comment(row) for row in rows]}


@router.post("/club/admin/comments/{comment_id}/delete")
async def delete_comment(request: Request, comment_id: int) -> dict:
    require_same_site(request)
    require_admin(request)
    if not invite_repo.delete_comment(conn_of(request), comment_id):
        raise HTTPException(404, "no such comment")
    return {"deleted": comment_id}
