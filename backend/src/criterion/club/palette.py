import colorsys
from functools import lru_cache
from pathlib import Path

from PIL import Image

from criterion.club import art

Rgb = tuple[int, int, int]
Swatch = tuple[float, Rgb]

OCHRE: Rgb = (0xB4, 0x84, 0x1E)
SWATCHES = 8
# Below this a colour reads as grey; HLS calls near-black "fully saturated", so chroma decides.
MIN_CHROMA = 0.12
RED_HUE = 4 / 360

BACKGROUNDS = {"sunken": 0.065, "ground": 0.085, "surface": 0.125, "surface-raised": 0.155}
LINES = {"line-faint": 0.17, "line": 0.22, "line-strong": 0.36}
TEXT_LIGHTNESS = 0.94
HOVER_LIFT = 0.06

# role: (whose hue, first lightness tried in percent, contrast it must reach on every background)
LADDERS = {
    "text-muted": ("seed", 60, 5.5),
    "text-faint": ("seed", 50, 4.5),
    "field-border": ("seed", 40, 3.0),
    "label": ("vivid", 55, 4.5),
    "accent": ("vivid", 50, 4.5),
    "danger-text": ("red", 60, 4.5),
    "danger": ("red", 45, 3.0),
}

_ON_BACKGROUNDS = {
    "text": 7.0,
    "highlight": 3.0,
    **{role: target for role, (_, _, target) in LADDERS.items()},
}
PAIRS: tuple[tuple[str, str, float], ...] = (
    *((role, ground, target) for role, target in _ON_BACKGROUNDS.items() for ground in BACKGROUNDS),
    ("on-accent", "accent", 4.5),
    ("on-accent", "accent-hover", 4.5),
    ("on-highlight", "highlight", 4.5),
)

# The page's own light look, for a card drawn without a poster.
STOCK = {
    "ground": "#f6f6f6",
    "text": "#252525",
    "text-muted": "#5f5f5f",
    "text-faint": "#6e6e6e",
    "label": "#86611a",
    "highlight": "#b4841e",
}


def hex_of(colour: Rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*colour)


def rgb_of(text: str) -> Rgb:
    return tuple(int(text[at : at + 2], 16) for at in (1, 3, 5))


def _linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def luminance(colour: Rgb) -> float:
    red, green, blue = (_linear(channel) for channel in colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: Rgb, other: Rgb) -> float:
    lighter, darker = sorted((luminance(one), luminance(other)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def chroma(colour: Rgb) -> float:
    return (max(colour) - min(colour)) / 255


def tone(hue: float, saturation: float, lightness: float) -> Rgb:
    return tuple(round(part * 255) for part in colorsys.hls_to_rgb(hue, lightness, saturation))


def _hls(colour: Rgb) -> tuple[float, float, float]:
    return colorsys.rgb_to_hls(*(channel / 255 for channel in colour))


def _hue(colour: Rgb) -> float:
    return _hls(colour)[0]


def _saturation(colour: Rgb, low: float, high: float) -> float:
    return min(max(_hls(colour)[2], low), high) * (chroma(colour) >= MIN_CHROMA)


def _lifted(colour: Rgb, by: float) -> Rgb:
    hue, lightness, saturation = _hls(colour)
    return tone(hue, saturation, min(lightness + by, 1.0))


def swatches(image: Image.Image) -> list[Swatch]:
    reduced = image.convert("RGB").quantize(SWATCHES, method=Image.Quantize.MEDIANCUT)
    colours, counts = reduced.getpalette(), reduced.getcolors()
    total = sum(count for count, _ in counts)
    return [(count / total, tuple(colours[at * 3 : at * 3 + 3])) for count, at in counts]


def seed(found: list[Swatch]) -> Rgb:
    return max(found, key=lambda swatch: swatch[0] * (0.25 + chroma(swatch[1])))[1]


def vivid(found: list[Swatch]) -> Rgb:
    best = max(found, key=lambda swatch: swatch[0] ** 0.5 * chroma(swatch[1]))[1]
    return best if chroma(best) >= MIN_CHROMA else OCHRE


def _climb(hue: float, saturation: float, start: int, target: float, grounds: list[Rgb]) -> Rgb:
    tones = (tone(hue, saturation, level / 100) for level in (*range(start, 100, 2), 100))
    return next(made for made in tones if all(contrast(made, on) >= target for on in grounds))


def _tones(found: list[Swatch]) -> dict[str, Rgb]:
    base, bright = seed(found), vivid(found)
    hues = {
        "seed": (_hue(base), _saturation(base, 0.0, 0.12)),
        "vivid": (_hue(bright), _saturation(bright, 0.4, 0.9)),
        "red": (RED_HUE, 0.75),
    }
    tint = (_hue(base), _saturation(base, 0.0, 0.45))
    grounds = {role: tone(*tint, level) for role, level in BACKGROUNDS.items()}
    climbed = {
        role: _climb(*hues[whose], start, target, list(grounds.values()))
        for role, (whose, start, target) in LADDERS.items()
    }
    return {
        **grounds,
        **{role: tone(*tint, level) for role, level in LINES.items()},
        "text": tone(*hues["seed"], TEXT_LIGHTNESS),
        **climbed,
        "accent-hover": _lifted(climbed["accent"], HOVER_LIFT),
        "on-accent": grounds["ground"],
        "highlight": climbed["accent"],
        "on-highlight": grounds["ground"],
    }


def scheme(found: list[Swatch]) -> dict[str, str]:
    return {role: hex_of(colour) for role, colour in _tones(found).items()}


@lru_cache(maxsize=256)
def _theme(thumb: Path) -> dict[str, str] | None:
    try:
        with Image.open(thumb) as image:
            theme = scheme(swatches(image))
    except art.FAILURES:
        theme = None
    return theme


# Art is content-addressed and the API is one worker, so a poster's theme is worked out once from
# the local thumb and never stored.
def theme_for(data_dir: Path, version: str | None) -> dict[str, str] | None:
    return _theme(art.art_path(data_dir, version, art.THUMB)) if version else None
