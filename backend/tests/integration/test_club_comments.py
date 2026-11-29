from datetime import UTC, datetime, timedelta

import pytest

from criterion.club import invites
from criterion.db import invite_repo

ADMIN = {"username": "ryan", "password": "projector"}
MEMBER = {"username": "guest", "password": ""}


def _at(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def _link(api, **fields) -> tuple[int, str]:
    api.post("/api/club/login", json=ADMIN)
    body = {"title": "Magnolia", "starts_at": _at(48), "status": "published", **fields}
    event_id = api.post("/api/club/admin/events", json=body).json()["screening"]["id"]
    code = api.post(f"/api/club/admin/events/{event_id}/invite").json()["invite"]["code"]
    api.post("/api/club/logout")
    return event_id, code


@pytest.fixture
def link(api) -> tuple[int, str]:
    return _link(api)


def _say(api, code: str, body: str = "Can’t wait", **fields):
    return api.post(f"/api/club/invites/{code}/comments", json={"body": body, **fields})


def _wall(api, code: str) -> dict:
    return api.get(f"/api/club/invites/{code}").json()


def _moderate(api, event_id: int) -> list[dict]:
    api.post("/api/club/login", json=ADMIN)
    comments = api.get(f"/api/club/admin/events/{event_id}/comments").json()["comments"]
    api.post("/api/club/logout")
    return comments


def test_a_new_invite_has_an_empty_open_wall(api, link):
    body = _wall(api, link[1])
    assert (body["comments"], body["commenting"]) == ([], True)


def test_a_signed_out_guest_leaves_a_comment(api, link):
    response = _say(api, link[1], "  Bringing popcorn  ", name=" Eli  Sunday ")
    assert response.status_code == 201
    posted = response.json()
    assert posted["commenting"] is True
    assert [(c["name"], c["body"]) for c in posted["comments"]] == [
        ("Eli Sunday", "Bringing popcorn")
    ]
    assert set(posted["comments"][0]) == {"id", "name", "body", "created_at"}
    assert _wall(api, link[1])["comments"] == posted["comments"]


def test_a_signed_in_comment_uses_the_account(api, link):
    api.post("/api/club/login", json=MEMBER)
    assert _say(api, link[1], name="Someone Else").json()["comments"][0]["name"] == "Guest"
    api.post("/api/club/logout")
    _say(api, link[1], name="Eli")
    assert [(c["name"], c["signed_in"]) for c in _moderate(api, link[0])] == [
        ("Guest", True),
        ("Eli", False),
    ]


def test_comments_read_oldest_first(api, link):
    for word in ("first", "second", "third"):
        _say(api, link[1], word, name="Eli")
    assert [c["body"] for c in _wall(api, link[1])["comments"]] == ["first", "second", "third"]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"body": "Hello", "name": "   "}, id="no-name"),
        pytest.param({"body": "   ", "name": "Eli"}, id="nothing-said"),
        pytest.param({"name": "Eli"}, id="no-body"),
        pytest.param({"body": "x" * 501, "name": "Eli"}, id="too-long"),
        pytest.param({"body": "Hello", "name": "x" * 81}, id="name-too-long"),
    ],
)
def test_comment_validation(api, link, body):
    assert api.post(f"/api/club/invites/{link[1]}/comments", json=body).status_code == 422
    assert _wall(api, link[1])["comments"] == []


@pytest.mark.parametrize(
    ("fields", "status", "open_wall"),
    [
        pytest.param({}, 201, True, id="upcoming"),
        pytest.param({"starts_at": _at(-30)}, 201, True, id="the-morning-after"),
        pytest.param({"starts_at": _at(-24 * 8)}, 403, False, id="over-a-week-ago"),
        pytest.param({"status": "cancelled"}, 403, False, id="cancelled"),
    ],
)
def test_when_the_wall_takes_comments(api, fields, status, open_wall):
    _, code = _link(api, **fields)
    assert _wall(api, code)["commenting"] is open_wall
    assert _say(api, code, name="Eli").status_code == status


@pytest.mark.parametrize(
    "code",
    [pytest.param("abcdefgh23", id="unknown-code"), pytest.param("draft", id="draft")],
)
def test_no_wall_behind_a_link_that_leads_nowhere(api, code):
    _, draft = _link(api, status="draft")
    assert _say(api, draft if code == "draft" else code, name="Eli").status_code == 404


def test_a_closed_wall_still_shows_what_was_said(api):
    event_id, code = _link(api)
    _say(api, code, "See you there", name="Eli")
    api.post("/api/club/login", json=ADMIN)
    body = {"title": "Magnolia", "starts_at": _at(48), "status": "cancelled"}
    api.post(f"/api/club/admin/events/{event_id}", json=body)
    api.post("/api/club/logout")
    wall = _wall(api, code)
    assert wall["commenting"] is False
    assert [c["body"] for c in wall["comments"]] == ["See you there"]


def test_a_wall_fills_up(api, link, monkeypatch):
    monkeypatch.setattr(invites, "COMMENT_CAP", 2)
    statuses = [_say(api, link[1], f"comment {i}", name="Eli").status_code for i in range(3)]
    assert statuses == [201, 201, 409]
    assert len(_wall(api, link[1])["comments"]) == 2


def test_one_full_wall_does_not_close_another(api, link, monkeypatch):
    monkeypatch.setattr(invites, "COMMENT_CAP", 1)
    _, other = _link(api, title="Clerks")
    assert _say(api, link[1], name="Eli").status_code == 201
    assert _say(api, other, name="Eli").status_code == 201


def test_comments_share_the_post_limit(api, link):
    statuses = [_say(api, link[1], f"comment {i}", name="Eli").status_code for i in range(31)]
    assert statuses[:30] == [201] * 30
    assert statuses[30] == 429


def test_a_cross_site_comment_is_refused(api, link):
    headers = {"Origin": "https://evil.example"}
    body = {"body": "Hello", "name": "Eli"}
    path = f"/api/club/invites/{link[1]}/comments"
    assert api.post(path, json=body, headers=headers).status_code == 403


def test_a_comment_is_kept_as_typed(api, link):
    said = '<script>alert("hi")</script>\nSecond line & more'
    assert _say(api, link[1], said, name="Eli").json()["comments"][0]["body"] == said


def test_comments_outlive_a_replaced_link(api, link):
    event_id, code = link
    _say(api, code, name="Eli")
    api.post("/api/club/login", json=ADMIN)
    new = api.post(f"/api/club/admin/events/{event_id}/invite/reset").json()["invite"]["code"]
    api.post("/api/club/logout")
    assert len(_wall(api, new)["comments"]) == 1


def test_an_admin_removes_a_comment(api, link):
    event_id, code = link
    _say(api, code, "Spam", name="Bot")
    _say(api, code, "Looking forward to it", name="Eli")
    spam = _moderate(api, event_id)[0]["id"]
    api.post("/api/club/login", json=ADMIN)
    assert api.post(f"/api/club/admin/comments/{spam}/delete").json() == {"deleted": spam}
    assert api.post(f"/api/club/admin/comments/{spam}/delete").status_code == 404
    api.post("/api/club/logout")
    assert [c["name"] for c in _wall(api, code)["comments"]] == ["Eli"]


@pytest.mark.parametrize(
    ("credentials", "status"),
    [pytest.param(None, 401, id="signed-out"), pytest.param(MEMBER, 403, id="member")],
)
def test_only_admins_moderate(api, link, credentials, status):
    event_id, code = link
    comment_id = _say(api, code, name="Eli").json()["comments"][0]["id"]
    api.post("/api/club/login", json=credentials) if credentials else None
    assert api.get(f"/api/club/admin/events/{event_id}/comments").status_code == status
    assert api.post(f"/api/club/admin/comments/{comment_id}/delete").status_code == status
    assert len(_wall(api, code)["comments"]) == 1


def test_no_comments_for_a_missing_screening(api):
    api.post("/api/club/login", json=ADMIN)
    assert api.get("/api/club/admin/events/999/comments").status_code == 404


def test_deleting_a_screening_clears_its_wall(api, link):
    event_id, code = link
    _say(api, code, name="Eli")
    api.post("/api/club/login", json=ADMIN)
    api.post(f"/api/club/admin/events/{event_id}/delete")
    assert invite_repo.list_comments(api.app.state.conn, event_id) == []


def test_a_comment_reveals_nothing_about_rsvps(api, link):
    event_id, code = link
    api.post(
        "/api/club/rsvp",
        json={"event_id": event_id, "answer": "no", "name": "Paul", "note": "secret"},
    )
    _say(api, code, name="Eli")
    text = api.get(f"/api/club/invites/{code}").text
    assert "Paul" not in text and "secret" not in text and "answer" not in text
