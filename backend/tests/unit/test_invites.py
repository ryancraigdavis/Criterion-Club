import pytest

from criterion.club import invites

SINCE = "2026-09-19T00:00:00+00:00"
LATER = "2026-09-20T00:30:00+00:00"
EARLIER = "2026-09-18T00:30:00+00:00"


def test_a_code_is_safe_to_text():
    code = invites.new_code()
    assert len(code) == invites.CODE_LENGTH
    assert set(code) <= set(invites.ALPHABET)
    assert code != invites.new_code()


def test_a_code_survives_the_trip_through_its_path():
    code = invites.new_code()
    assert invites.code_in(invites.path_of(code)) == code


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("/i/abcdefgh23", "abcdefgh23", id="plain"),
        pytest.param("/i/abcdefgh23/", "abcdefgh23", id="trailing-slash"),
        pytest.param("/i/abcdefgh23?fbclid=x", "abcdefgh23", id="tracking-query"),
        pytest.param("", None, id="no-header"),
        pytest.param("/", None, id="home"),
        pytest.param("/admin", None, id="admin"),
        pytest.param("/i/", None, id="no-code"),
        pytest.param("/i/abc", None, id="too-short"),
        pytest.param("/i/ABCDEFGH23", None, id="uppercase"),
        pytest.param("/i/abcde-gh23", None, id="punctuation"),
        pytest.param("/i/abcdefgh23/more", None, id="deeper-path"),
        pytest.param("/api/club/invites/abcdefgh23", None, id="the-api-itself"),
        pytest.param("/x/i/abcdefgh23", None, id="not-at-the-root"),
    ],
)
def test_code_in(path, expected):
    assert invites.code_in(path) == expected


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        pytest.param({"status": "published", "starts_at": LATER}, "open", id="upcoming"),
        pytest.param({"status": "published", "starts_at": SINCE}, "open", id="still-showing"),
        pytest.param({"status": "published", "starts_at": EARLIER}, "past", id="finished"),
        pytest.param({"status": "cancelled", "starts_at": LATER}, "cancelled", id="cancelled"),
        pytest.param({"status": "cancelled", "starts_at": EARLIER}, "cancelled", id="called-off"),
        pytest.param({"status": "draft", "starts_at": LATER}, "hidden", id="draft"),
        pytest.param(None, "hidden", id="no-such-invite"),
    ],
)
def test_state_of(row, expected):
    assert invites.state_of(row, SINCE) == expected


def test_the_admin_link_is_the_public_address():
    card = "/api/club-art/invite-0123456789ab.jpg"
    assert invites.admin("abcdefgh23", "https://club.example.com", card) == {
        "code": "abcdefgh23",
        "url": "https://club.example.com/i/abcdefgh23",
        "card_url": card,
    }
