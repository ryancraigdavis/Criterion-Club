from datetime import UTC, datetime, timedelta

import pytest

from criterion.config import Settings
from criterion.db import invite_repo

ADMIN = {"username": "ryan", "password": "projector"}
MEMBER = {"username": "guest", "password": ""}
FRIDAY_730PM_CHICAGO = "2030-09-21T00:30:00+00:00"
SITE = "https://club.example.com"


@pytest.fixture
def settings(data_dir):
    return Settings(
        emby_server_url="http://emby.test",
        emby_server_api="key",
        data_dir=data_dir,
        session_secret="test-session-secret",
        club_admins="Ryan",
        mosaic_collection="",
        club_timezone="America/Chicago",
        frontend_origin=SITE,
    )


@pytest.fixture
def admin(api):
    api.post("/api/club/login", json=ADMIN)
    return api


def _at(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def _create(api, **fields) -> dict:
    body = {"title": "Magnolia", "starts_at": _at(48), "status": "published", **fields}
    response = api.post("/api/club/admin/events", json=body)
    assert response.status_code == 201, response.text
    return response.json()["screening"]


def _invite(api, event_id: int) -> dict:
    response = api.post(f"/api/club/admin/events/{event_id}/invite")
    assert response.status_code == 200, response.text
    return response.json()["invite"]


def _og(api, path: str) -> str:
    return api.get("/api/club/og", headers={"X-Original-URI": path}).text


def test_opening_an_invite_twice_keeps_the_link(admin):
    screening = _create(admin)
    first = _invite(admin, screening["id"])
    assert first["url"] == f"{SITE}/i/{first['code']}"
    assert _invite(admin, screening["id"]) == first


def test_each_screening_has_its_own_link(admin):
    first = _invite(admin, _create(admin)["id"])
    second = _invite(admin, _create(admin, title="Clerks")["id"])
    assert first["code"] != second["code"]


def test_reset_replaces_the_link(admin):
    screening = _create(admin)
    old = _invite(admin, screening["id"])
    new = admin.post(f"/api/club/admin/events/{screening['id']}/invite/reset").json()["invite"]
    assert new["code"] != old["code"]
    assert admin.get(f"/api/club/invites/{old['code']}").status_code == 404
    assert admin.get(f"/api/club/invites/{new['code']}").status_code == 200
    assert _invite(admin, screening["id"]) == new


def test_the_invite_shows_the_screening_to_anyone_with_the_link(admin):
    screening = _create(admin, item_id="m1", location="The basement", message="Bring snacks")
    code = _invite(admin, screening["id"])["code"]
    admin.post("/api/club/logout")
    assert admin.get(f"/api/club/invites/{code}").json() == {
        "screening": admin.get("/api/club/next").json()["screening"],
        "state": "open",
    }


@pytest.mark.parametrize(
    ("fields", "status", "state"),
    [
        pytest.param({}, 200, "open", id="upcoming"),
        pytest.param({"starts_at": "2020-01-01T00:00:00+00:00"}, 200, "past", id="finished"),
        pytest.param({"status": "cancelled"}, 200, "cancelled", id="cancelled"),
        pytest.param({"status": "draft"}, 404, None, id="draft"),
    ],
)
def test_what_a_link_answers(admin, fields, status, state):
    code = _invite(admin, _create(admin, **fields)["id"])["code"]
    response = admin.get(f"/api/club/invites/{code}")
    assert response.status_code == status
    assert response.json().get("state") == state


def test_an_unknown_code_is_not_found(api):
    assert api.get("/api/club/invites/abcdefgh23").status_code == 404


def test_the_invite_carries_no_rsvp_data(admin):
    screening = _create(admin)
    code = _invite(admin, screening["id"])["code"]
    admin.post("/api/club/logout")
    admin.post(
        "/api/club/rsvp",
        json={"event_id": screening["id"], "answer": "yes", "name": "Eli", "note": "secret"},
    )
    text = admin.get(f"/api/club/invites/{code}").text
    assert "Eli" not in text
    assert "secret" not in text
    assert "rsvp" not in text


@pytest.mark.parametrize(
    ("credentials", "status"),
    [pytest.param(None, 401, id="signed-out"), pytest.param(MEMBER, 403, id="member")],
)
@pytest.mark.parametrize("action", ["invite", "invite/reset"])
def test_only_admins_make_links(admin, credentials, status, action):
    screening = _create(admin)
    admin.post("/api/club/logout")
    admin.post("/api/club/login", json=credentials) if credentials else None
    path = f"/api/club/admin/events/{screening['id']}/{action}"
    assert admin.post(path).status_code == status


@pytest.mark.parametrize("action", ["invite", "invite/reset"])
def test_no_link_for_a_missing_screening(admin, action):
    assert admin.post(f"/api/club/admin/events/999/{action}").status_code == 404


def test_cross_site_requests_make_no_links(admin):
    screening = _create(admin)
    headers = {"Origin": "https://evil.example"}
    path = f"/api/club/admin/events/{screening['id']}/invite"
    assert admin.post(path, headers=headers).status_code == 403


def test_deleting_a_screening_ends_its_link(admin):
    screening = _create(admin)
    code = _invite(admin, screening["id"])["code"]
    admin.post(f"/api/club/admin/events/{screening['id']}/delete")
    assert admin.get(f"/api/club/invites/{code}").status_code == 404
    assert _og(admin, f"/i/{code}") == admin.get("/api/club/og").text


def test_the_preview_describes_the_invite(admin):
    screening = _create(
        admin, item_id="m1", starts_at=FRIDAY_730PM_CHICAGO, location="The basement"
    )
    code = _invite(admin, screening["id"])["code"]
    text = _og(admin, f"/i/{code}")
    assert (
        '<meta property="og:title" '
        'content="You’re invited: There Will Be Blood · Fri, Sep 20 · 7:30 PM" />'
    ) in text
    assert 'content="Friday, September 20 at 7:30 PM · The basement"' in text
    assert f'<meta property="og:url" content="{SITE}/i/{code}" />' in text
    assert f"{SITE}/api/club-art/" in text and "-og.jpg" in text


def test_the_preview_is_the_invited_screening_not_the_next_one(admin):
    _create(admin, title="Sooner", starts_at=_at(24))
    later = _create(admin, title="Later", starts_at=_at(240))
    code = _invite(admin, later["id"])["code"]
    assert "You’re invited: Later" in _og(admin, f"/i/{code}?utm=1")
    assert "Sooner · Criterion Club" in _og(admin, "/")
    assert "Sooner · Criterion Club" in admin.get("/api/club/og").text


@pytest.mark.parametrize(
    ("fields", "title"),
    [
        pytest.param({"status": "cancelled"}, "Cancelled: Magnolia · ", id="cancelled"),
        pytest.param(
            {"starts_at": "2020-01-01T00:00:00+00:00"}, "Magnolia · Criterion Club", id="finished"
        ),
    ],
)
def test_the_preview_for_a_link_that_is_over(admin, fields, title):
    code = _invite(admin, _create(admin, **fields)["id"])["code"]
    assert f'property="og:title" content="{title}' in _og(admin, f"/i/{code}")


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/i/abcdefgh23", id="unknown-code"),
        pytest.param("/i/../admin", id="not-a-code"),
        pytest.param("draft", id="draft"),
    ],
)
def test_the_preview_falls_back_for_links_that_lead_nowhere(admin, path):
    draft = _invite(admin, _create(admin, title="Hidden", status="draft")["id"])["code"]
    asked = f"/i/{draft}" if path == "draft" else path
    text = _og(admin, asked)
    assert '<meta property="og:title" content="Criterion Club" />' in text
    assert f'<meta property="og:url" content="{SITE}" />' in text
    assert "Hidden" not in text


def test_the_preview_escapes_what_admins_type(admin):
    screening = _create(admin, title='Tom & Jerry "Live"', location="<b>Garage</b>")
    text = _og(admin, f"/i/{_invite(admin, screening['id'])['code']}")
    assert "Tom &amp; Jerry &quot;Live&quot;" in text
    assert "&lt;b&gt;Garage&lt;/b&gt;" in text
    assert "<b>" not in text


def test_the_preview_never_fails(admin, monkeypatch):
    def broken(conn, code):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(invite_repo, "event_for_code", broken)
    response = admin.get("/api/club/og", headers={"X-Original-URI": "/i/abcdefgh23"})
    assert response.status_code == 200
    assert '<meta property="og:title" content="Criterion Club" />' in response.text
    assert "error" not in response.text
