import re
import secrets
import sqlite3
from datetime import datetime, timedelta

from criterion.club import events

# No hyphen, underscore or look-alike characters: message apps clip trailing punctuation off a link.
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
CODE_LENGTH = 10
HIDDEN = "hidden"
# The wall stays open a week past the screening, for the morning-after verdicts.
COMMENT_WINDOW = timedelta(days=7)
COMMENT_CAP = 200
_PATH = re.compile(r"^/i/([a-z0-9]{6,24})/?(?:\?.*)?$")
_BY_STATUS = {"draft": HIDDEN, "cancelled": "cancelled"}


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def path_of(code: str) -> str:
    return f"/i/{code}"


def code_in(path: str) -> str | None:
    found = _PATH.match(path)
    return found.group(1) if found else None


def state_of(row: sqlite3.Row | None, since: str) -> str:
    timed = "open" if row is not None and events.is_open(row, since) else "past"
    return _BY_STATUS.get(row["status"], timed) if row is not None else HIDDEN


def public(row: sqlite3.Row, state: str, theme: dict | None) -> dict:
    return {"screening": events.public(row), "state": state, "theme": theme}


def commenting(row: sqlite3.Row, now: datetime) -> bool:
    return events.is_open(row, events.canonical(now - COMMENT_WINDOW))


def comment(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "body": row["body"],
        "created_at": row["created_at"],
    }


def admin_comment(row: sqlite3.Row) -> dict:
    return {**comment(row), "signed_in": row["emby_user_id"] is not None}


def wall(rows: list[sqlite3.Row], taking: bool) -> dict:
    return {"comments": [comment(row) for row in rows], "commenting": taking}


def admin(code: str, site_url: str, card_url: str | None) -> dict:
    return {"code": code, "url": f"{site_url}{path_of(code)}", "card_url": card_url}
