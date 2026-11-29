import colorsys
import re
from itertools import product

import pytest
from PIL import Image

from criterion.club import art, palette

HUES = range(0, 360, 30)
SATURATIONS = (0.0, 0.3, 0.7, 1.0)
LIGHTNESSES = (0.03, 0.2, 0.5, 0.8, 0.97)


def _colour(hue: int, saturation: float, lightness: float) -> palette.Rgb:
    return palette.tone(hue / 360, saturation, lightness)


def _poster(hue: int, saturation: float, lightness: float) -> list[palette.Swatch]:
    return [
        (0.6, _colour(hue, saturation, lightness)),
        (0.3, _colour((hue + 150) % 360, 1.0, 0.5)),
        (0.1, (250, 250, 250)),
    ]


def _ratio(theme: dict[str, str], front: str, back: str) -> float:
    return palette.contrast(palette.rgb_of(theme[front]), palette.rgb_of(theme[back]))


@pytest.mark.parametrize(
    ("hue", "saturation", "lightness"),
    [
        pytest.param(*colour, id="h{}-s{}-l{}".format(*colour))
        for colour in product(HUES, SATURATIONS, LIGHTNESSES)
    ],
)
def test_every_pair_keeps_its_contrast(hue, saturation, lightness):
    theme = palette.scheme(_poster(hue, saturation, lightness))
    short = [
        (front, back, minimum)
        for front, back, minimum in palette.PAIRS
        if _ratio(theme, front, back) < minimum
    ]
    assert short == []


@pytest.mark.parametrize(
    "found",
    [
        pytest.param([(1.0, (4, 0, 0))], id="near-black"),
        pytest.param([(0.7, (20, 20, 20)), (0.3, (235, 235, 235))], id="black-and-white"),
        pytest.param([(1.0, (128, 128, 128))], id="grey"),
    ],
)
def test_a_poster_without_colour_gets_the_club_ochre(found):
    assert palette.vivid(found) == palette.OCHRE
    theme = palette.scheme(found)
    ground = palette.rgb_of(theme["ground"])
    assert len(set(ground)) == 1
    accent_hue = colorsys.rgb_to_hls(*(part / 255 for part in palette.rgb_of(theme["accent"])))[0]
    ochre_hue = colorsys.rgb_to_hls(*(part / 255 for part in palette.OCHRE))[0]
    assert accent_hue == pytest.approx(ochre_hue, abs=0.02)


def test_a_small_bright_colour_beats_a_large_dull_one():
    found = [(0.8, (30, 30, 34)), (0.2, (200, 20, 30))]
    assert palette.seed(found) == (30, 30, 34)
    assert palette.vivid(found) == (200, 20, 30)


def test_the_ground_is_dark_and_takes_the_posters_hue():
    theme = palette.scheme([(1.0, (30, 100, 200))])
    red, green, blue = palette.rgb_of(theme["ground"])
    assert blue > green > red
    assert palette.luminance((red, green, blue)) < 0.02


def test_every_role_is_a_hex_colour():
    theme = palette.scheme(_poster(200, 0.7, 0.5))
    assert all(re.fullmatch(r"#[0-9a-f]{6}", value) for value in theme.values())
    assert {front for front, _, _ in palette.PAIRS} | set(palette.BACKGROUNDS) <= set(theme)


@pytest.mark.parametrize(
    ("one", "other", "expected"),
    [
        pytest.param((0, 0, 0), (255, 255, 255), 21.0, id="black-on-white"),
        pytest.param((255, 255, 255), (0, 0, 0), 21.0, id="order-does-not-matter"),
        pytest.param((90, 90, 90), (90, 90, 90), 1.0, id="itself"),
        pytest.param((0xB4, 0x84, 0x1E), (255, 255, 255), 3.35, id="ochre-on-white"),
    ],
)
def test_contrast(one, other, expected):
    assert palette.contrast(one, other) == pytest.approx(expected, abs=0.01)


def test_hex_round_trip():
    assert palette.rgb_of(palette.hex_of((18, 52, 86))) == (18, 52, 86)


def test_swatches_weigh_colours_by_area():
    image = Image.new("RGB", (40, 40), (10, 20, 200))
    image.paste((220, 30, 30), (0, 0, 40, 10))
    found = palette.swatches(image)
    assert sum(share for share, _ in found) == pytest.approx(1.0)
    share, colour = max(found)
    assert share == pytest.approx(0.75, abs=0.02)
    assert colour[2] > colour[0]


def _thumb(data_dir, version: str, colour: palette.Rgb):
    path = art.art_path(data_dir, version, art.THUMB)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", art.THUMB_SIZE, colour).save(path, "WEBP")
    return path


def test_a_theme_comes_from_the_local_thumb_once(data_dir):
    path = _thumb(data_dir, "blue", (30, 100, 200))
    theme = palette.theme_for(data_dir, "blue")
    red, green, blue = palette.rgb_of(theme["ground"])
    assert blue > green > red
    path.unlink()
    assert palette.theme_for(data_dir, "blue") == theme


@pytest.mark.parametrize(
    "version", [pytest.param(None, id="no-poster"), pytest.param("gone", id="file-missing")]
)
def test_no_theme_without_art(data_dir, version):
    assert palette.theme_for(data_dir, version) is None


def test_a_broken_thumb_has_no_theme(data_dir):
    path = _thumb(data_dir, "broken", (1, 2, 3))
    path.write_bytes(b"not an image")
    assert palette.theme_for(data_dir, "broken") is None
