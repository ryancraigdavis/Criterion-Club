from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from criterion.club import art, card, palette

ZONE = ZoneInfo("America/Chicago")
THEME = palette.scheme([(1.0, (30, 100, 200))])
TEXT = card.Card("You’re invited", "Magnolia", "Friday, September 20 at 7:30 PM", "The basement")
LONG = "The Discreet Charm of the Bourgeoisie and a Great Many Other Words Besides All of Those"


def _row(**overrides) -> dict:
    return {
        "title": "Magnolia",
        "starts_at": "2030-09-21T00:30:00+00:00",
        "location": "The basement",
        "art_version": None,
        **overrides,
    }


def _poster(data_dir, version: str) -> None:
    art.art_dir(data_dir).mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (600, 900), (30, 100, 200)).save(art.art_path(data_dir, version), "WEBP")
    thumb = Image.new("RGB", art.THUMB_SIZE, (30, 100, 200))
    thumb.save(art.art_path(data_dir, version, art.THUMB), "WEBP")


@pytest.mark.parametrize(
    ("poster", "roles"),
    [
        pytest.param(Image.new("RGB", (200, 300), (30, 100, 200)), THEME, id="with-a-poster"),
        pytest.param(None, palette.STOCK, id="without-one"),
    ],
)
def test_the_card_is_link_preview_sized(poster, roles):
    image = card.compose(poster, roles, TEXT)
    assert image.size == (1200, 630)
    assert image.getpixel((1190, 10)) == palette.rgb_of(roles["ground"])


def test_the_poster_fills_the_left_edge():
    image = card.compose(Image.new("RGB", (200, 300), (30, 100, 200)), THEME, TEXT)
    assert image.getpixel((10, 315)) == (30, 100, 200)
    assert image.getpixel((card.POSTER[0] + 2, 315)) == palette.rgb_of(THEME["highlight"])


@pytest.mark.parametrize(
    ("title", "size", "lines"),
    [
        pytest.param("M", card.TITLE_SIZES[0], 1, id="one-letter"),
        pytest.param("There Will Be Blood", card.TITLE_SIZES[0], 2, id="two-lines-at-full-size"),
        pytest.param(LONG, card.TITLE_SIZES[-1], card.MAX_LINES, id="too-long-is-cut-off"),
        pytest.param("七人の侍", card.TITLE_SIZES[0], 0, id="nothing-the-font-can-draw"),
    ],
)
def test_title_lines(title, size, lines):
    font, wrapped = card.title_lines(title, 654)
    assert (font.size, len(wrapped)) == (size, lines)
    assert all(font.getlength(line) <= 654 for line in wrapped)


def test_a_title_the_font_cannot_draw_still_makes_a_card():
    text = card.Card("You’re invited", "七人の侍", "Friday, September 20 at 7:30 PM", "")
    assert card.compose(None, palette.STOCK, text).size == (1200, 630)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("Żółć — Ærø", "Żółć — Ærø", id="extended-latin-is-kept"),
        pytest.param("Seven Samurai 七人の侍", "Seven Samurai", id="undrawable-is-dropped"),
        pytest.param("  spaced   out  ", "spaced out", id="whitespace-is-tidied"),
    ],
)
def test_drawable(text, expected):
    font, _ = card.title_lines("x", 654)
    assert card.drawable(font, text) == expected


@pytest.mark.parametrize(
    ("state", "label"),
    [
        pytest.param("open", "You’re invited", id="open"),
        pytest.param("cancelled", "Cancelled", id="cancelled"),
        pytest.param("past", "We watched", id="past"),
        pytest.param("hidden", "You’re invited", id="a-draft-previews-as-open"),
    ],
)
def test_what_a_card_says(state, label):
    assert card.card_of(_row(), ZONE, state) == card.Card(
        label, "Magnolia", "Friday, September 20 at 7:30 PM", "The basement"
    )


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"title": "Clerks"}, id="title"),
        pytest.param({"starts_at": "2030-09-22T00:30:00+00:00"}, id="date"),
        pytest.param({"location": "The garage"}, id="place"),
        pytest.param({"art_version": "new"}, id="poster"),
    ],
)
def test_anything_drawn_changes_the_name(change):
    before, after = _row(), _row(**change)
    names = [
        card.card_name(card.card_of(row, ZONE, "open"), row["art_version"])
        for row in (before, before, after)
    ]
    assert names[0] == names[1] != names[2]
    assert names[0].startswith("invite-")


def test_the_state_changes_the_name():
    row = _row()
    assert card.card_name(card.card_of(row, ZONE, "open"), None) != card.card_name(
        card.card_of(row, ZONE, "cancelled"), None
    )


@pytest.mark.parametrize(
    "version", [pytest.param("blue", id="with-a-poster"), pytest.param(None, id="without-one")]
)
def test_a_card_is_built_once(data_dir, version, monkeypatch):
    _poster(data_dir, version) if version else None
    row = _row(art_version=version)
    name = card.ensure_card(data_dir, row, ZONE, "open")
    with Image.open(card.card_path(data_dir, name)) as image:
        assert (image.format, image.size) == ("JPEG", (1200, 630))

    def never(*args, **kwargs):
        raise AssertionError("the card was drawn twice")

    monkeypatch.setattr(card, "compose", never)
    assert card.ensure_card(data_dir, row, ZONE, "open") == name


def test_a_poster_that_has_gone_missing_falls_back_to_the_plain_card(data_dir):
    name = card.ensure_card(data_dir, _row(art_version="gone"), ZONE, "open")
    with Image.open(card.card_path(data_dir, name)) as image:
        assert image.getpixel((1190, 10)) == pytest.approx(
            palette.rgb_of(palette.STOCK["ground"]), abs=2
        )


def test_a_card_that_cannot_be_written_is_not_claimed(data_dir, monkeypatch):
    def full(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(art, "save_atomically", full)
    assert card.ensure_card(data_dir, _row(), ZONE, "open") is None
