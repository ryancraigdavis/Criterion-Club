import pytest

from criterion.club import guests, sessions

SECRET = "s3cret"
NOW = 1_800_000_000.0


@pytest.fixture
def token() -> str:
    return guests.issue("name:eli sunday", SECRET, NOW)


def test_round_trip(token):
    assert guests.person_of(token, SECRET, NOW + 10) == "name:eli sunday"


def test_a_guest_token_is_not_a_session():
    token = guests.issue("u-ryan", SECRET, NOW)
    with pytest.raises(ValueError):
        sessions.read(token, SECRET, NOW)


def test_a_session_is_not_a_guest_token():
    token = sessions.issue("u-ryan", "Ryan", SECRET, NOW)
    assert guests.person_of(token, SECRET, NOW) is None


@pytest.mark.parametrize(
    ("mangle", "secret", "at"),
    [
        pytest.param(lambda t: t, "other-secret", NOW, id="wrong-secret"),
        pytest.param(lambda t: t, "", NOW, id="no-secret"),
        pytest.param(lambda t: t, SECRET, NOW + guests.TTL_SECONDS, id="expired"),
        pytest.param(lambda t: t[:-2] + "xx", SECRET, NOW, id="tampered"),
        pytest.param(lambda t: "", SECRET, NOW, id="empty"),
        pytest.param(lambda t: "not-a-token", SECRET, NOW, id="garbage"),
    ],
)
def test_refused(token, mangle, secret, at):
    assert guests.person_of(mangle(token), secret, at) is None


def test_no_secret_issues_nothing_usable():
    assert guests.person_of(guests.issue("name:eli", "", NOW), "", NOW) is None
