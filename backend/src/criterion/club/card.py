import hashlib
import json
import sqlite3
from dataclasses import astuple, dataclass
from functools import reduce
from pathlib import Path
from zoneinfo import ZoneInfo

import structlog
from PIL import Image, ImageDraw, ImageFont, ImageOps

from criterion.club import art, palette, preview

log = structlog.get_logger()

SIZE = (1200, 630)
POSTER = (420, 630)
MARGIN = 60
RULE = 6
# Bump when the drawing changes, so cards already on disk are not mistaken for the new look.
LAYOUT = "1"
FONTS = Path(__file__).with_name("fonts")
SERIF = FONTS / "SourceSerif4-Semibold.ttf"
SANS = FONTS / "Jost-500-Medium.ttf"
TITLE_SIZES = (76, 64, 54, 46)
MAX_LINES = 3
LEADING = 1.16
LABELS = {"open": "You’re invited", "cancelled": "Cancelled", "past": "We watched"}
FOOTER = "Criterion Club"


@dataclass(frozen=True)
class Card:
    label: str
    title: str
    when: str
    place: str


@dataclass(frozen=True)
class Line:
    text: str
    font: ImageFont.FreeTypeFont
    fill: str
    tracking: float = 0.0
    before: int = 0
    after: int = 0

    @property
    def height(self) -> int:
        return self.before + round(self.font.size * LEADING) + self.after


# Pinned to the basic layout engine: Raqm, where it happens to be installed, measures differently,
# and the card must wrap the same on a laptop as in the container.
def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)


def drawable(font: ImageFont.FreeTypeFont, text: str) -> str:
    missing = bytes(font.getmask("￿"))
    kept = (ch for ch in text if ch.isspace() or bytes(font.getmask(ch)) != missing)
    return " ".join("".join(kept).split())


def _extend(font: ImageFont.FreeTypeFont, width: int):
    def step(lines: list[str], word: str) -> list[str]:
        joined = f"{lines[-1]} {word}".strip()
        return [*lines[:-1], joined] if font.getlength(joined) <= width else [*lines, word]

    return step


def wrap(font: ImageFont.FreeTypeFont, text: str, width: int) -> list[str]:
    return [line for line in reduce(_extend(font, width), text.split(), [""]) if line]


def title_lines(title: str, width: int) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    fonts = [_font(SERIF, size) for size in TITLE_SIZES]
    wrapped = [(font, wrap(font, drawable(font, title), width)) for font in fonts]
    font, lines = next((fit for fit in wrapped if len(fit[1]) <= MAX_LINES), wrapped[-1])
    return font, lines[:MAX_LINES]


def _lines(card: Card, roles: dict[str, str], width: int) -> list[Line]:
    label, detail = _font(SANS, 26), _font(SANS, 34)
    title_font, title = title_lines(card.title, width)
    details = [
        Line(drawable(detail, card.when), detail, roles["text"], before=20, after=8),
        Line(drawable(detail, card.place), detail, roles["text-muted"]),
    ]
    return [
        Line(drawable(label, card.label).upper(), label, roles["label"], tracking=4.0, after=22),
        *(Line(text, title_font, roles["text"]) for text in title),
        *(line for line in details if line.text),
    ]


def _write(draw: ImageDraw.ImageDraw, left: float, top: float, line: Line) -> None:
    for ch in line.text:
        draw.text((left, top), ch, font=line.font, fill=line.fill)
        left += line.font.getlength(ch) + line.tracking


def _stack(draw: ImageDraw.ImageDraw, left: int, lines: list[Line]) -> None:
    top = (SIZE[1] - sum(line.height for line in lines)) / 2
    for line in lines:
        _write(draw, left, top + line.before, line)
        top += line.height


def compose(poster: Image.Image | None, roles: dict[str, str], card: Card) -> Image.Image:
    sheet = Image.new("RGB", SIZE, roles["ground"])
    draw = ImageDraw.Draw(sheet)
    edge = POSTER[0] if poster else 0
    sheet.paste(ImageOps.fit(poster, POSTER, Image.Resampling.LANCZOS), (0, 0)) if poster else None
    draw.rectangle((edge, 0, edge + RULE - 1, SIZE[1]), fill=roles["highlight"])
    left = edge + RULE + MARGIN
    _stack(draw, left, _lines(card, roles, SIZE[0] - left - MARGIN))
    footer = Line(FOOTER.upper(), _font(SANS, 20), roles["text-faint"], tracking=3.0)
    _write(draw, left, SIZE[1] - MARGIN - footer.font.size, footer)
    return sheet


def card_of(row: sqlite3.Row, zone: ZoneInfo, state: str) -> Card:
    return Card(
        label=LABELS.get(state, LABELS["open"]),
        title=row["title"],
        when=preview.when_text(row["starts_at"], zone),
        place=row["location"] or "",
    )


def card_name(card: Card, art_version: str | None) -> str:
    inputs = json.dumps([LAYOUT, *astuple(card), art_version])
    return f"invite-{hashlib.sha1(inputs.encode()).hexdigest()[:12]}"


def card_path(data_dir: Path, name: str) -> Path:
    return art.art_dir(data_dir) / f"{name}.jpg"


def card_url(name: str) -> str:
    return f"/api/club-art/{name}.jpg"


def card_image(name: str) -> dict:
    return {"path": card_url(name), "width": SIZE[0], "height": SIZE[1]}


def _poster(data_dir: Path, version: str | None) -> Image.Image | None:
    path = art.art_path(data_dir, version) if version else None
    return Image.open(path).convert("RGB") if path and path.exists() else None


def _build(data_dir: Path, card: Card, version: str | None, path: Path) -> None:
    poster = _poster(data_dir, version)
    roles = (palette.theme_for(data_dir, version) if poster else None) or palette.STOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    art.save_atomically(compose(poster, roles, card), path, "JPEG", quality=90, subsampling=0)


# The name is a hash of everything drawn, so a changed date or poster is a new file and the
# `immutable` header on club-art stays honest. Replaced cards are left behind, like all art.
def ensure_card(data_dir: Path, row: sqlite3.Row, zone: ZoneInfo, state: str) -> str | None:
    card = card_of(row, zone, state)
    name = card_name(card, row["art_version"])
    path = card_path(data_dir, name)
    try:
        path.exists() or _build(data_dir, card, row["art_version"], path)
    except art.FAILURES as error:
        log.warning("invite_card_failed", title=row["title"], error=str(error))
        name = None
    return name
