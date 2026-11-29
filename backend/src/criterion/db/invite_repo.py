import sqlite3
from datetime import UTC, datetime


def _now() -> str:
    return datetime.now(UTC).isoformat()


def invite_for(conn: sqlite3.Connection, event_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM club_invites WHERE event_id = ?", (event_id,)).fetchone()


def ensure_invite(conn: sqlite3.Connection, event_id: int, code: str) -> sqlite3.Row:
    with conn:
        conn.execute(
            "INSERT INTO club_invites (event_id, code, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(event_id) DO NOTHING",
            (event_id, code, _now()),
        )
    return invite_for(conn, event_id)


def replace_invite(conn: sqlite3.Connection, event_id: int, code: str) -> sqlite3.Row:
    with conn:
        conn.execute(
            "INSERT INTO club_invites (event_id, code, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(event_id) DO UPDATE SET code=excluded.code, "
            "created_at=excluded.created_at",
            (event_id, code, _now()),
        )
    return invite_for(conn, event_id)


def event_for_code(conn: sqlite3.Connection, code: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT e.* FROM club_events e JOIN club_invites i ON i.event_id = e.id WHERE i.code = ?",
        (code,),
    ).fetchone()


def delete_for_event(conn: sqlite3.Connection, event_id: int) -> None:
    with conn:
        conn.execute("DELETE FROM club_invites WHERE event_id = ?", (event_id,))
        conn.execute("DELETE FROM club_comments WHERE event_id = ?", (event_id,))


# The count and the insert are one statement, so the cap holds without a second query.
def insert_comment(conn: sqlite3.Connection, fields: dict, cap: int) -> bool:
    with conn:
        cursor = conn.execute(
            "INSERT INTO club_comments (event_id, name, emby_user_id, body, created_at) "
            "SELECT :event_id, :name, :emby_user_id, :body, :now "
            "WHERE (SELECT count(*) FROM club_comments WHERE event_id = :event_id) < :cap",
            {**fields, "now": _now(), "cap": cap},
        )
    return cursor.rowcount > 0


def list_comments(conn: sqlite3.Connection, event_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM club_comments WHERE event_id = ? ORDER BY created_at, id", (event_id,)
    ).fetchall()


def delete_comment(conn: sqlite3.Connection, comment_id: int) -> bool:
    with conn:
        cursor = conn.execute("DELETE FROM club_comments WHERE id = ?", (comment_id,))
    return cursor.rowcount > 0
