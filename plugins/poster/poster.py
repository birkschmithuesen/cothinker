# CoThinker — plugins/poster: the poster block (issue #98)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Composes one table's announcement poster from its prologue and a
generated image (ported from the previous one-day application's
`poster.py`/`poster_agent.py`; image rendering itself stays
`plugins/image_generation`'s job, issue #97).

`PosterBlock` consumes `block_output` events:

- `{"prologue": {"narration": str, "lines": [{"role", "text"}, ...]}}` --
  once eligible (phase cue `6`, "Prologue") and not already composing, this
  starts one attempt: a title turn and a motif turn (`plugins/poster/agent`,
  through the injected `compose`), then `{"image_request": {"prompt",
  "size", "ref"}}` is emitted for `plugins/image_generation` to answer.
- `{"image": {"ref", "artefact"} | {"ref", "error"}}` -- the matching
  reply. An `error` means no poster, nothing else (the previous
  application's own rule). Otherwise the raw image (already written by
  `plugins/image_generation` under the session's `artefacts/` directory,
  read back through `ctx.session_dir`) gets its title strip composed on
  (`compose_poster`) and is written as `poster-<nn>.png`.

`phase` events gate when composing may start (cue `6`, "Prologue"). The poster is offered as
soon as it is written: composing starts only from a table's final prologue, so a composed poster
is a finished group, and the wall shows it in place of the group's dot from then on (the
reference run of the original build did so at cue 6). Publishing to guests is the release
block's own operator action, not this block's. `ctx.emit` carries a
`ViewIntent(id="poster:<nn>", kind="artefact")`, payload `{"artefact", "title", "w", "h",
"version"}`, the phone and the wall both read -- `<nn>` is the table id, taken from
`ctx.session_dir.name` (the table's own session directory, `<run>/tables/<nn>`, same path every
table-scoped block gets).

No title/motif/image backend is chosen here (out of scope, same posture as
`plugins/image_generation`'s own `render`): `compose` defaults to
`blocks.poster.agent.no_text_backend`, which always raises, and an
unanswered motif turn falls back to the raw prologue narration -- the
previous application's own default when no motif call is made.
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Mapping, Optional, Sequence

from plugins.poster import agent
from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

REPO = Path(__file__).resolve().parents[2]

CUE_COMPOSE = "6"       # "Prologue": the table's results become available

POSTER_W = 768
POSTER_H = 1088

TITLE_MAX_CHARS = 40
TITLE_MAX_WORDS = 6
TITLE_QUOTES = "\"'„“”‚‘’"                 # stripped; »« are not, they reject
PLACEHOLDER = re.compile(r"\bP\d+\b")
MOTIF_MAX_CHARS = 2000
LETTERING_WORDS = ("logo", "watermark", "signature", "caption")

# Model-facing only, never on a surface: the frame every image request carries,
# the previous application's own `FORMAT_BLOCK`.
FORMAT_BLOCK = ("Portrait theatre announcement poster, {w}×{h} pixels, one single image. No "
                "lettering, no words, no numbers, no logos, no signatures anywhere in the image. "
                "Keep the lower fifth calm and dark enough for a title to be set over it.")

# --- the title band (the previous application's own look, carried over) ----
TITLE_FONT_PATH = REPO / "stage" / "static" / "workshop" / "limelight-400-latin.ttf"
TITLE_FONT_FAMILY = "Limelight"
STRIP_FRAC = 176 / 1088                    # band height / image height
STRIP_FONT_FRAC = 52 / 768                 # nominal font px / image width
STRIP_PAD_FRAC = 36 / 768                  # side padding / image width
STRIP_LINE_HEIGHT = 1.15
STRIP_TRACKING_EM = 0.04
STRIP_MAX_LINES = 2
STRIP_MIN_FONT_FRAC = 0.5                  # shrink-to-fit floor, x the nominal size
CREAM = (236, 226, 204)                    # band fallback when the image has no paper frame
INK = (28, 22, 18)                         # title colour on the band
GOLD = (201, 163, 84)                      # the two rules framing the title
RULE_INSET_FRAC = 0.06                     # rule start/end inset / image width
RULE_GAP_EM = 0.85                         # rule distance from the block centre, x font size
FRAME_SAMPLE_FRAC = 0.02                   # left-edge sample width / image width
FRAME_MIN_LIGHT = 450                      # sum(RGB) at or above = a paper-light frame


class TitleFontError(RuntimeError):
    """The design-system title font could not be loaded."""


def load_title_font(size: int, font_path: Path = TITLE_FONT_PATH):
    from PIL import ImageFont
    try:
        font = ImageFont.truetype(str(font_path), size)
    except Exception as e:  # noqa: BLE001 -- re-raised as the one loud error
        raise TitleFontError(f"title font {Path(font_path).name} not loadable: "
                             f"{type(e).__name__}: {e}") from e
    family = font.getname()[0]
    if family != TITLE_FONT_FAMILY:
        raise TitleFontError(f"title font {Path(font_path).name} is {family!r}, "
                             f"not {TITLE_FONT_FAMILY!r}")
    return font


def _line_width(font, text: str, tracking_px: float) -> float:
    return font.getlength(text) + tracking_px * max(0, len(text) - 1)


def _balanced_two(font, words: list, tracking_px: float) -> Optional[list]:
    """The 2-line break with the narrowest wider line (no orphan word below)."""
    if len(words) < 2:
        return None
    best_w, best = float("inf"), None
    for i in range(1, len(words)):
        ls = [" ".join(words[:i]), " ".join(words[i:])]
        widest = max(_line_width(font, ln, tracking_px) for ln in ls)
        if widest < best_w:
            best_w, best = widest, ls
    return best


def _block_fits(lines: list, size: int, strip_h: int) -> bool:
    return len(lines) * size * STRIP_LINE_HEIGHT + 2 * size * (RULE_GAP_EM - 0.5) + 4 <= strip_h


def fit_strip_title(title: str, width: int, strip_h: int, *, font_path: Path = TITLE_FONT_PATH):
    """`(font, lines, size)`: one line preferred -- the largest size <=
    `STRIP_FONT_FRAC` of `width` down to the shrink-to-fit floor that sets
    `title` on one line within the padded width; only when no one-line size
    fits, the largest size that sets a balanced 2-line break. At the floor
    the title is set on one line anyway (best effort)."""
    nominal = max(1, round(width * STRIP_FONT_FRAC))
    floor = max(1, int(nominal * STRIP_MIN_FONT_FRAC))
    max_w = width - 2 * round(width * STRIP_PAD_FRAC)
    words = title.split()
    for size in range(nominal, floor - 1, -1):
        font = load_title_font(size, font_path)
        tracking = size * STRIP_TRACKING_EM
        if _line_width(font, title, tracking) <= max_w and _block_fits([title], size, strip_h):
            return font, [title], size
    if STRIP_MAX_LINES >= 2:
        for size in range(nominal, floor - 1, -1):
            font = load_title_font(size, font_path)
            tracking = size * STRIP_TRACKING_EM
            lines = _balanced_two(font, words, tracking)
            if (lines and all(_line_width(font, ln, tracking) <= max_w for ln in lines)
                    and _block_fits(lines, size, strip_h)):
                return font, lines, size
    font = load_title_font(floor, font_path)
    return font, [title], floor


def band_colour(img) -> tuple:
    """The poster's own paper-frame colour: the median of a thin strip at
    the image's left edge (middle third), so the band continues the frame
    without a seam; `CREAM` when that edge is not paper-light."""
    from PIL import ImageStat
    w, h = img.size
    edge = img.crop((0, h // 3, max(1, round(w * FRAME_SAMPLE_FRAC)), 2 * h // 3))
    med = tuple(int(v) for v in ImageStat.Stat(edge).median[:3])
    return med if sum(med) >= FRAME_MIN_LIGHT else CREAM


def render_strip(width: int, strip_h: int, title: Optional[str], band_rgb: tuple, *,
                 font_path: Path = TITLE_FONT_PATH):
    """The band alone (`width` x `strip_h`), in `band_rgb`, the title burned
    in dark ink, upper case, centred, between two gold rules. No/empty
    title (or a font that fails to load) -> the same band, empty -- a
    consistent size on the wall either way."""
    from PIL import Image, ImageDraw
    strip = Image.new("RGB", (width, strip_h), band_rgb)
    draw = ImageDraw.Draw(strip)
    text = title.strip().upper() if isinstance(title, str) and title.strip() else ""
    if not text:
        return strip
    try:
        font, lines, size = fit_strip_title(text, width, strip_h, font_path=font_path)
    except TitleFontError:
        return strip
    tracking = size * STRIP_TRACKING_EM
    line_h = size * STRIP_LINE_HEIGHT
    asc, desc = font.getmetrics()
    top = (strip_h - len(lines) * line_h) / 2
    half = len(lines) * line_h / 2 + size * (RULE_GAP_EM - 0.5)
    mid = strip_h / 2
    x0, x1 = round(width * RULE_INSET_FRAC), width - round(width * RULE_INSET_FRAC)
    rule_w = max(1, round(width / 384))
    for y_rule in (max(rule_w, mid - half), min(strip_h - 1 - rule_w, mid + half)):
        draw.line([(x0, y_rule), (x1, y_rule)], fill=GOLD, width=rule_w)
    for i, line in enumerate(lines):
        x = (width - _line_width(font, line, tracking)) / 2
        y = top + i * line_h + (line_h - (asc + desc)) / 2
        for ch in line:                      # per-glyph advance = letter-spacing
            draw.text((x, y), ch, font=font, fill=INK)
            x += font.getlength(ch) + tracking
    return strip


def compose_poster(image_bytes: bytes, title: Optional[str], *,
                   font_path: Path = TITLE_FONT_PATH) -> bytes:
    """The served poster: `image_bytes` extended by a title band below it
    (`STRIP_FRAC` of its height), a thin gold seam between the two. Always
    PNG (every raw image `plugins/image_generation` hands back already is)."""
    from PIL import Image, ImageDraw
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    w, h = img.size
    strip_h = round(h * STRIP_FRAC)
    band = band_colour(img)
    strip = render_strip(w, strip_h, title, band, font_path=font_path)
    out = Image.new("RGB", (w, h + strip_h), band)
    out.paste(img, (0, 0))
    out.paste(strip, (0, h))
    seam_w = max(1, round(w / 256))
    ImageDraw.Draw(out).line([(0, h + seam_w // 2), (w, h + seam_w // 2)], fill=GOLD, width=seam_w)
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()


# --- prompts (the "## system\n...\n## user\n..." shape of prompts/poster_title*.md,
# prompts/poster_motif.en.md) ------------------------------------------------

_PROMPT_RE = re.compile(r"\s*## system[ \t]*\n(.*?)\n## user[ \t]*\n(.*)\Z", re.S)


def parse_prompt(text: str) -> Optional[tuple]:
    m = _PROMPT_RE.match(text)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def prologue_lines(prologue: Mapping) -> str:
    out = []
    for line in prologue.get("lines") or []:
        if isinstance(line, Mapping) and isinstance(line.get("role"), str) \
                and isinstance(line.get("text"), str):
            out.append(f"{line['role']}: {line['text']}")
    return "\n".join(out)


def prologue_narration(prologue: Mapping) -> str:
    narration = prologue.get("narration")
    return narration.strip() if isinstance(narration, str) else ""


def build_title_user(template: str, prologue: Mapping) -> str:
    return (template.replace("{narration}", prologue_narration(prologue))
                    .replace("{lines}", prologue_lines(prologue)))


def build_motif_user(template: str, title: Optional[str], prologue: Mapping) -> str:
    return (template.replace("{title}", title or "")
                    .replace("{narration}", prologue_narration(prologue))
                    .replace("{lines}", prologue_lines(prologue)))


def build_image_prompt(motif: str, style: str, width: int, height: int) -> str:
    """Motif, style, format -- always in this order."""
    parts = [motif.strip(), style.strip(), FORMAT_BLOCK.format(w=width, h=height)]
    return "\n\n".join(p for p in parts if p)


def accept_title(raw) -> Optional[str]:
    """Strip whitespace and surrounding quotes; 1-40 characters, at most
    `TITLE_MAX_WORDS` words, no placeholder, no »«, no line break."""
    if not isinstance(raw, str):
        return None
    s = raw
    while True:
        t = s.strip().strip(TITLE_QUOTES)
        if t == s:
            break
        s = t
    if not (1 <= len(s) <= TITLE_MAX_CHARS) or len(s.split()) > TITLE_MAX_WORDS:
        return None
    if PLACEHOLDER.search(s) or "»" in s or "«" in s or "\n" in s or "\r" in s:
        return None
    return s


def accept_motif(raw) -> Optional[str]:
    """Length + forbidden-content check for the motif reply -- no
    placeholder, no »« (a transcript quote), no request for lettering or a
    watermark in the image."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not (1 <= len(s) <= MOTIF_MAX_CHARS):
        return None
    if PLACEHOLDER.search(s) or "»" in s or "«" in s:
        return None
    low = s.lower()
    if any(w in low for w in LETTERING_WORDS):
        return None
    return s


class PosterPlugin:
    id = "poster"
    api_version = PLUGIN_API_VERSION

    def __init__(self, compose: agent.Compose = agent.no_text_backend) -> None:
        self._compose = compose
        self._ctx: Optional[PluginContext] = None
        self._width = POSTER_W
        self._height = POSTER_H
        self._style = ""
        self._title_prompt = ""
        self._motif_prompt = ""
        self._eligible = False
        self._version = 0
        self._pending_ref: Optional[str] = None
        self._title: Optional[str] = None
        self._poster_name: Optional[str] = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._width = int(config.get("width", POSTER_W))
        self._height = int(config.get("height", POSTER_H))
        self._style = str(config.get("style") or "")
        self._title_prompt = str(config.get("title_prompt") or "")
        self._motif_prompt = str(config.get("motif_prompt") or "")

    def stop(self) -> None:
        pass

    def _nn(self) -> str:
        return self._ctx.session_dir.name

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._ctx is None:
            return ()
        if ev.kind == "phase":
            return self._on_phase(ev.payload)
        if ev.kind != "block_output":
            return ()
        out: list[CoreEvent] = []
        prologue = ev.payload.get("prologue")
        if isinstance(prologue, Mapping) and self._eligible and self._pending_ref is None \
                and self._poster_name is None:
            out.extend(self._start_compose(prologue))
        image = ev.payload.get("image")
        if isinstance(image, Mapping) and self._pending_ref is not None \
                and image.get("ref") == self._pending_ref:
            self._finish_compose(image)
        return tuple(out)

    def _on_phase(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        to = payload.get("to")
        if to == CUE_COMPOSE:
            self._eligible = True
        return ()

    def _start_compose(self, prologue: Mapping) -> Sequence[CoreEvent]:
        self._version += 1
        title = self._compose_title(prologue)
        motif = self._compose_motif(title, prologue)
        self._title = title
        image_text = motif or prologue_narration(prologue)
        prompt = build_image_prompt(image_text, self._style, self._width, self._height)
        ref = f"poster:{self._nn()}:{self._version}"
        self._pending_ref = ref
        return (CoreEvent("block_output", {"image_request": {
            "prompt": prompt, "size": {"width": self._width, "height": self._height},
            "ref": ref}}),)

    def _compose_title(self, prologue: Mapping) -> Optional[str]:
        parsed = parse_prompt(self._title_prompt)
        if parsed is None:
            return None
        system, template = parsed
        user = build_title_user(template, prologue)
        return accept_title(agent.run(self._compose, system, user, "title"))

    def _compose_motif(self, title: Optional[str], prologue: Mapping) -> Optional[str]:
        parsed = parse_prompt(self._motif_prompt)
        if parsed is None:
            return None
        system, template = parsed
        user = build_motif_user(template, title, prologue)
        return accept_motif(agent.run(self._compose, system, user, "motif"))

    def _finish_compose(self, image: Mapping) -> None:
        self._pending_ref = None
        if image.get("error"):
            return                              # the previous application's own rule: no poster
        name = image.get("artefact")
        if not isinstance(name, str):
            return
        path = Path(self._ctx.session_dir) / "artefacts" / name
        try:
            data = path.read_bytes()
        except OSError:
            return
        poster_bytes = compose_poster(data, self._title)
        poster_name = f"poster-{self._nn()}.png"
        self._ctx.artefact_bytes(poster_name, poster_bytes)
        self._poster_name = poster_name
        self._offer()

    def _offer(self) -> None:
        nn = self._nn()
        self._ctx.emit(ViewIntent(
            id=f"poster:{nn}", block=self.id, kind="artefact", audience="room",
            payload={"artefact": self._poster_name, "title": self._title or "",
                     "w": self._width, "h": self._height, "version": self._version}))


def make_plugin() -> PosterPlugin:
    return PosterPlugin()
