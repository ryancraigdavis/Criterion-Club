import re
import secrets
import sqlite3

from criterion.club import events

# No hyphen, underscore or look-alike characters: message apps clip trailing punctuation off a link.
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
CODE_LENGTH = 10
HIDDEN = "hidden"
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


def admin(code: str, site_url: str, card_url: str | None) -> dict:
    return {"code": code, "url": f"{site_url}{path_of(code)}", "card_url": card_url}
