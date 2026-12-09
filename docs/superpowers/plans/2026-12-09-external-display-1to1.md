# External display: 1:1 port of the original wall and floor — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** At every cue, the External Display wall (every segment) and floor draw what the previous implementation drew (issue #382). Proof: old | new sheets rendered from the same recorded data.

**Architecture:** There are three parts.
1. The design gate renderer (`tools/design_gate/render_external_display.py`) learns the reference's window variants and a replay mode that serves recorded payloads. It also gains an old|new sheet composer.
2. The pages map a wall's metres onto its last segment, as the previous pages did. The grid fade is keyed on the cue table, not on one instance's label key.
3. The display server (`render.py`, `display.py`, `room_source.py`, `app.py`) restores the previous server's theme layout, poster slots, poster-title scrub, speaker highlight, 1b timer start, feedback-wall folding, seat-QR gate and goodbye headline.

Spec: `docs/superpowers/specs/2026-12-09-external-display-1to1-design.md`. Evidence: `docs/superpowers/specs/2026-12-09-external-display-1to1-measurements.md` (cited as "measurements §x").

**Tech Stack:** Python 3.11, FastAPI router, pytest; plain ES modules tested through `node --input-type=module` (Node 22); Pillow; Playwright (reviewer-only, never a test dependency).

## Global Constraints

- Test command for every task: `python3 -m pytest -q <path>` (targeted). The full suite (`python3 -m pytest -q` at the root) runs once at the end. No task touches `stt/`, so the stt suite is not needed. If a task does end up touching `stt/`, also run `cd stt && python -m pytest -q`.
- Every new behaviour gets a test that fails on today's code. Each task names the mutant that test kills.
- Surfaces take colour, type and spacing from `surfaces/design/tokens.yaml` only (ADR 0023). No colour, font or size literal goes into `surfaces/external_display/static/*` or its CSS.
- Any change to a file listed in `surfaces/external_display/PROVENANCE.toml` updates that row's `sha256`, and its `note` if the behaviour changed, in the same commit. `tests/test_external_display.py::test_static_files_listed_and_clean` enforces this for `static/`. Task 16 extends the check to every row.
- A new static file must be imported by a page, and it gets its own PROVENANCE row with `reviewed = true`. The same test enforces both.
- Public content is invented. No venue, city, person, team or instance theme names. The reference instance's layout, strings and renders stay in a local private directory and are never committed.
- Commits: `git commit -s`. No `Co-Authored-By` naming a real mailbox. No internal task ids in messages. English everywhere.
- Cite the previous implementation as `original:<path>:<line>`: "the previous implementation (private, read-only reference material)".

## Gate list — deliberate differences, not implemented

Each line: **deliberate, needs the maintainer's yes**. Nothing on this list is implemented by this plan. A "yes" for "revert" turns the line into a follow-up issue.

- **G1 (A-1, B-10) Term growth.** The port keeps the newer original's growth, `max(0, weight − 1)` × 3.0, not the reference's `max(0, weight − 2)` × 1.0. **Deliberate, needs the maintainer's yes.**
- **G2 (A-2) Final overlap pass.** The port keeps the newer original's extra `resolveOverlaps` + `horizontalSweep` pass. Term and theme-label positions at cues 5 and 8 can differ slightly. **Deliberate, needs the maintainer's yes.**
- **G3 (A-3) Hint wrap.** A hint still too wide at the minimum font wraps onto two lines (port-only). Unreachable with real copy. **Deliberate, needs the maintainer's yes.**
- **G4 (A-5, A-6) Timing and demo.** The pending wall is applied in `setTimeout(…, 0)`, and there is no mic-seat poll in the demo replay. No visual effect. **Deliberate, needs the maintainer's yes.**
- **G5 (token look, ADR 0023/0033)** applies to every surface:
  - ground `#12101A`, not black;
  - heading face is the token sans, with weight 800 synthesised;
  - the Q8 hint colour equals the normal hint colour;
  - the blackout and floor backgrounds are the surface token;
  - the mic badge polarity is flipped;
  - role and edge colours come from tokens (measurements §B and §C token lists).

  **Deliberate, needs the maintainer's yes.**
- **G6 (B-11, C-6) Icon recolour regex.** The regex is widened from `#000` to `#0+`. No change for icons that use `#000`. **Deliberate, needs the maintainer's yes.**
- **G7 (C-2) Non-default floor presets.** `?layout=grid` and `?layout=optimized` number the ring 1..N, not 1,2,3,4,8,7,6,5. The default preset is unaffected. **Deliberate, needs the maintainer's yes.**
- **G8 (E-2, E-8 partly) Data outside the display surface.** Three items:
  - leftover terms of a theme round go to theme 0 instead of the nearest hub vector (`blocks/contrast_pairs/__init__.py:158`);
  - the theme block's live term input;
  - the feedback wall's similarity links, its room-wide theme round and the contrasts from it.

  None of these reach the display through today's intents. **Deliberate, needs the maintainer's yes** (scope widening or follow-up issues).
- **G9 (E-9, E-10, E-11, E-15) Desk-driven state.** Room modes pressed on the desk (and `welcome`), the room reset and `reset_at`, the Wi-Fi QR source, and the timer t0 restore after a process restart. None of them appears in a reference render. **Deliberate, needs the maintainer's yes.**
- **G10 (E-4 timing, E-5) Poster after release; group quote flag.** Two items:
  - The design (§5.3) lists both as fixes. The plan moves them here because no intent carries a release or quote signal: `room_source.py` produces no `released` flag (module docstring). Gating posters on release would hide every live poster.
  - The quote flag only changes the page's "empty group" test.

  The poster-title scrub (the other half of E-4) is Task 12. **Deliberate, needs the maintainer's yes.**
- **G11 (C-10) Pixel line widths.** Line widths stay 4 px literals. They are equal at the reference scale (233.3 px/m) and relatively heavier only on a coarser room. **Deliberate, needs the maintainer's yes.**
- **G12 Example fixture coverage.** The design (§5.4) wanted a poster at every example table. Table 03 keeps finishing without one: `tests/test_one_day_scenario.py:34` pins that case (issue #344). Cue 9's theme group with poster is pinned on tables 01 and 02. **Deliberate, needs the maintainer's yes.**

The drawn differences of the measurements map to tasks as follows. Everything else is identical code (measurements §A–§C "code-identical"), content (category c), or on the gate list.

| Difference | Task |
|---|---|
| §1-1 window and titles | Task 1 |
| §1-3, A-11, B-2…B-6, C-9 metres → segment | Task 5 |
| E-12 heights | Task 6 |
| C-3 grid fade | Task 7 |
| A-9 goodbye headline | Task 8 |
| §D reference-shaped example | Task 9 |
| E-3 poster slots | Task 10 |
| E-1 theme layout | Task 11 |
| E-4 title scrub | Task 12 |
| E-6 speaker, E-7 1b timer | Task 13 |
| E-8 feedback fold | Task 14 |
| C-4 seat-QR gate | Task 3 |
| cold-load grid fade (§D last row) | Task 1 settle wait |
| same-data comparison | Tasks 2, 4, 17 |

## File map

| File | Responsibility | Tasks |
|---|---|---|
| `tools/design_gate/viewport.py` | page and variant viewports (pure) | 1 |
| `tools/design_gate/render_external_display.py` | render states, variants, replay, old\|new sheets | 1, 2, 4 |
| `tools/design_gate/replay_source.py` (new) | read a recorded run, serve its payloads as a display | 4 |
| `surfaces/external_display/app.py` | router: desk-driven polls from the display when it has them | 3 |
| `surfaces/external_display/display.py` | seat-QR gate, cue payload with goodbye headline | 3, 8 |
| `surfaces/external_display/static/wall-metres.js` (new) | metres → segment pixels, timer/QR/goodbye/obstacle boxes (pure) | 5 |
| `surfaces/external_display/static/wall-config.js`, `page-layout.js`, `room-grid.js` | use `wall-metres.js`; no strip shift | 5 |
| `surfaces/external_display/layout.py` | optional explicit segment height | 6 |
| `surfaces/external_display/static/room-mode-cues.js` (new) | which room mode fades the grid (pure) | 7 |
| `surfaces/external_display/static/floor.js`, `wall.js` | use `room-mode-cues.js` | 7 |
| `surfaces/external_display/render.py` | grid-fade flag, poster slots, theme layout, title scrub, 1b timer, feedback fold | 7, 10–14 |
| `surfaces/external_display/theme_layout.py` (new) | the previous theme layout (pure port) | 11 |
| `surfaces/external_display/room_source.py` | speaking seat from the table's `turn` intent | 13 |
| `instances/example-workshop/content/external-display/layout.json` | reference-shaped invented room | 9 |
| `tests/golden/external_display/*` | goldens | 15 |
| `surfaces/external_display/PROVENANCE.toml` | sha256 + notes | every task touching a listed file, 16 |

---

### Task 1: Reference window variants and the settle wait

The reference renders use a 1920 x 1080 window for the wall ("full"), each segment at its own size, a full-page panorama, the floor canvas and a 1920 x 1080 room (measurements §1). The overlay title sizes to the window (§1-1), so the comparison needs the same windows. The grid fades over the 8 s room motion and the cluster transition takes 12 s (§D last row), so any shot waits 13 s.

**Files:**
- Modify: `tools/design_gate/viewport.py`
- Modify: `tools/design_gate/render_external_display.py:49-50` (default wait), `:123-136` (`--wait-ms` default)
- Test: `tests/test_design_gate_viewport.py`

**Interfaces:**
- Produces:
  - `variant_viewport(surface: str, variant: str, layout: Layout) -> tuple[int, int, bool, str]` returns (width, height, full_page, extra query);
  - `WALL_WINDOW = (1920, 1080)`;
  - `wall_variants(layout) -> list[str]`, i.e. `["full", <segment names in layout order>, "panorama"]`;
  - `SETTLE_MS = 13000` in `render_external_display.py`.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_design_gate_viewport.py`)

```python
import pytest

from tools.design_gate.viewport import WALL_WINDOW, variant_viewport, wall_variants


def _example():
    return load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))


def test_full_wall_variant_is_the_reference_window_not_the_panorama():
    # mutant killed: "full" sized like the whole canvas (the 4500 x 400 window of #382)
    assert variant_viewport("wall", "full", _example()) == (1920, 1080, False, "")
    assert WALL_WINDOW == (1920, 1080)


def test_segment_variant_is_that_segment_at_its_own_size():
    # mutant killed: a segment crop opened at the panorama size, or without ?wall=
    layout = _example()
    seg = layout.page_geometry()["walls"][2]
    assert variant_viewport("wall", seg["name"], layout) == (
        round(seg["width"]), round(seg["height"]), False, f"&wall={seg['name']}")


def test_panorama_variant_is_a_full_page_shot_of_the_whole_canvas():
    layout = _example()
    walls = layout.page_geometry()["walls"]
    assert variant_viewport("wall", "panorama", layout) == (
        round(sum(w["width"] for w in walls)), round(max(w["height"] for w in walls)), True, "")


def test_floor_and_room_variants():
    layout = _example()
    assert variant_viewport("floor", "full", layout) == (*page_viewport("floor", layout), False, "")
    assert variant_viewport("room", "full", layout) == (1920, 1080, False, "")


def test_wall_variants_follow_the_layout_order():
    names = [w["name"] for w in _example().page_geometry()["walls"]]
    assert wall_variants(_example()) == ["full", *names, "panorama"]


def test_unknown_variant_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        variant_viewport("wall", "ceiling", _example())


def test_settle_wait_outlasts_the_longest_motion(monkeypatch, tmp_path):
    # mutant killed: a 3-5 s wait that shoots the cold-load grid mid-fade (measurements §D)
    import inspect
    from tools.design_gate import render_external_display as rx
    assert rx.SETTLE_MS >= 13000
    assert inspect.signature(rx.render_states).parameters["wait_ms"].default == rx.SETTLE_MS
    seen = {}
    monkeypatch.setattr(rx, "render_states",
                        lambda out, inst, states, wait: seen.update(wait=wait) or [])
    assert rx.main([str(tmp_path), "--no-sheet"]) == 0
    assert seen["wait"] == rx.SETTLE_MS
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python3 -m pytest -q tests/test_design_gate_viewport.py`
Expected: FAIL. `ImportError: cannot import name 'WALL_WINDOW'` (the whole module errors at collection).

- [ ] **Step 3: Implement**

`tools/design_gate/viewport.py`: append

```python
WALL_WINDOW = (1920, 1080)   # the reference's "full" wall shot and its room page


def wall_variants(layout: Layout) -> list[str]:
    """The wall shots the reference run made: the window, every segment, the panorama."""
    return ["full", *[w["name"] for w in layout.page_geometry()["walls"]], "panorama"]


def variant_viewport(surface: str, variant: str, layout: Layout) -> tuple[int, int, bool, str]:
    """(width, height, full_page, extra query) of one reference shot."""
    if surface == "room":
        return (*WALL_WINDOW, False, "")
    if surface == "floor":
        return (*page_viewport("floor", layout), False, "")
    if surface != "wall":
        raise ValueError(f"unknown surface {surface!r}")
    walls = layout.page_geometry()["walls"]
    if variant == "full":
        return (*WALL_WINDOW, False, "")
    if variant == "panorama":
        return (round(sum(w["width"] for w in walls)), round(max(w["height"] for w in walls)), True, "")
    for w in walls:
        if w["name"] == variant:
            return (round(w["width"]), round(w["height"]), False, f"&wall={variant}")
    raise ValueError(f"unknown wall variant {variant!r}")
```

`tools/design_gate/render_external_display.py`: add after `DEFAULT_INSTANCE`

```python
# Longer than the longest page motion (motion-values.js: cluster transition 12 s, room fade
# 8 s), so a cold load is never caught mid-fade (measurements §D, grid at cues 5 and 9).
SETTLE_MS = 13000
```

Change the `render_states` signature default to `wait_ms: int = SETTLE_MS`, and `main`'s `ap.add_argument("--wait-ms", type=int, default=SETTLE_MS)`.

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `python3 -m pytest -q tests/test_design_gate_viewport.py tests/test_design_gate_render_wiring.py`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
git add tools/design_gate/viewport.py tools/design_gate/render_external_display.py tests/test_design_gate_viewport.py
git commit -s -m "design gate: reference window variants and a 13 s settle wait (#382)"
```

---

### Task 2: Old|new sheet composer and pairing

No existing public tool fits. `contact_sheet()` tiles one run, and the reference rig's comparison module lives in the private reference repository, hard-wired to the reference instance. So this task adds a small generic composer next to `contact_sheet()`, reusing Pillow.

**Files:**
- Modify: `tools/design_gate/render_external_display.py` (new functions after `contact_sheet`, CLI flag `--old`)
- Test: `tests/test_design_gate_sheets.py` (new)

**Interfaces:**
- Consumes: the reference run's `manifest.json`. Its `states[]` rows carry `state` (checkpoint), `surface`, `variant` and `png` (path relative to the run directory). PNGs live at `<run>/<surface>/<checkpoint>__<variant>.png`.
- Produces:
  - `side_by_side(old_png: Path, new_png: Path, out: Path, label: str) -> Path`;
  - `pair_renders(old_dir: Path, new_dir: Path, out_dir: Path) -> dict` with `{"pairs": [...], "missing": [...]}`, also written to `out_dir/pairs.json`;
  - `sheet_exit_code(result: dict) -> int`, which is 1 when an old `wall` or `floor` render has no partner.
- New renders use the same relative layout: `<new_dir>/<surface>/<checkpoint>__<variant>.png` (Task 4 writes them).

- [ ] **Step 1: Write the failing tests** (`tests/test_design_gate_sheets.py`)

```python
"""Old | new sheets per surface, checkpoint and variant (#382)."""
from __future__ import annotations

import json

from PIL import Image

from tools.design_gate import render_external_display as rx


def _png(path, size, colour):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, colour).save(path)
    return path


def test_side_by_side_puts_old_left_new_right_at_one_height(tmp_path):
    old = _png(tmp_path / "o.png", (200, 100), "red")
    new = _png(tmp_path / "n.png", (400, 400), "blue")
    out = rx.side_by_side(old, new, tmp_path / "s.png", "wall 5 front")
    im = Image.open(out).convert("RGB")
    # mutant killed: new image not scaled to the old one's height (or the sides swapped)
    assert im.height == rx.SHEET_HEADER_PX + 100
    assert im.getpixel((10, rx.SHEET_HEADER_PX + 50)) == (255, 0, 0)
    assert im.getpixel((im.width - 10, rx.SHEET_HEADER_PX + 50)) == (0, 0, 255)


def test_side_by_side_stacks_a_panorama(tmp_path):
    old = _png(tmp_path / "o.png", (11049, 300), "red")
    new = _png(tmp_path / "n.png", (10800, 300), "blue")
    im = Image.open(rx.side_by_side(old, new, tmp_path / "s.png", "panorama")).convert("RGB")
    # mutant killed: a 21 000 px wide sheet nobody can read
    assert im.width == 10800
    assert im.getpixel((10, rx.SHEET_HEADER_PX + 10)) == (255, 0, 0)
    assert im.getpixel((10, im.height - 10)) == (0, 0, 255)


def test_pairing_by_surface_checkpoint_variant_and_missing_partners(tmp_path):
    old_dir, new_dir, out = tmp_path / "old", tmp_path / "new", tmp_path / "out"
    rows = []
    for surface, cp, var in [("wall", "5", "front"), ("floor", "5", "full"),
                             ("wall", "9", "full"), ("phone", "5", "seat1")]:
        _png(old_dir / surface / f"{cp}__{var}.png", (40, 20), "red")
        rows.append({"state": cp, "surface": surface, "variant": var,
                     "png": f"{surface}/{cp}__{var}.png"})
    (old_dir / "manifest.json").write_text(json.dumps({"states": rows}), encoding="utf-8")
    _png(new_dir / "wall" / "5__front.png", (40, 20), "blue")
    _png(new_dir / "floor" / "5__full.png", (40, 20), "blue")
    result = rx.pair_renders(old_dir, new_dir, out)
    assert [(p["surface"], p["checkpoint"], p["variant"]) for p in result["pairs"]] == [
        ("wall", "5", "front"), ("floor", "5", "full")]
    # mutant killed: an old render without a partner silently dropped
    assert result["missing"] == [{"surface": "wall", "checkpoint": "9", "variant": "full",
                                  "reason": "no new render"}]
    assert (out / "wall-5-front.png").is_file()
    assert json.loads((out / "pairs.json").read_text(encoding="utf-8")) == result
    assert rx.sheet_exit_code(result) == 1
    assert rx.sheet_exit_code({"pairs": [], "missing": [
        {"surface": "room", "checkpoint": "2", "variant": "full", "reason": "no new render"}]}) == 0
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_design_gate_sheets.py`
Expected: FAIL, `AttributeError: module ... has no attribute 'side_by_side'`.

- [ ] **Step 3: Implement** (in `render_external_display.py`, after `contact_sheet`; add `import json` at the top)

```python
SHEET_HEADER_PX = 24
SHEET_GAP_PX = 8
STACK_ABOVE_PX = 4000      # wider than this: old above new instead of side by side
COMPARED_SURFACES = ("wall", "floor", "room")


def side_by_side(old_png: Path, new_png: Path, out: Path, label: str) -> Path:
    """Old left and new right at the old one's height; a panorama is stacked instead."""
    from PIL import Image, ImageDraw

    old, new = Image.open(old_png).convert("RGB"), Image.open(new_png).convert("RGB")
    if max(old.width, new.width) > STACK_ABOVE_PX:
        w = min(old.width, new.width)
        old = old.resize((w, max(1, round(old.height * w / old.width))))
        new = new.resize((w, max(1, round(new.height * w / new.width))))
        sheet = Image.new("RGB", (w, SHEET_HEADER_PX + old.height + SHEET_GAP_PX + new.height), "#444")
        sheet.paste(old, (0, SHEET_HEADER_PX))
        sheet.paste(new, (0, SHEET_HEADER_PX + old.height + SHEET_GAP_PX))
        caption = f"{label}   old above | new below"
    else:
        h = old.height
        new = new.resize((max(1, round(new.width * h / new.height)), h))
        sheet = Image.new("RGB", (old.width + SHEET_GAP_PX + new.width, SHEET_HEADER_PX + h), "#444")
        sheet.paste(old, (0, SHEET_HEADER_PX))
        sheet.paste(new, (old.width + SHEET_GAP_PX, SHEET_HEADER_PX))
        caption = f"{label}   old left | new right"
    ImageDraw.Draw(sheet).text((8, 6), caption, fill="white")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def pair_renders(old_dir: Path, new_dir: Path, out_dir: Path) -> dict:
    """One sheet per old wall/floor/room render whose new partner exists; the rest listed."""
    manifest = json.loads((old_dir / "manifest.json").read_text(encoding="utf-8"))
    pairs, missing = [], []
    for row in manifest.get("states", []):
        surface, cp, variant = row.get("surface"), row.get("state"), row.get("variant")
        if surface not in COMPARED_SURFACES:
            continue
        new = new_dir / surface / f"{cp}__{variant}.png"
        if not new.is_file():
            missing.append({"surface": surface, "checkpoint": cp, "variant": variant,
                            "reason": "no new render"})
            continue
        sheet = side_by_side(old_dir / row["png"], new, out_dir / f"{surface}-{cp}-{variant}.png",
                             f"{surface}  {cp}  {variant}")
        pairs.append({"surface": surface, "checkpoint": cp, "variant": variant, "sheet": sheet.name})
    result = {"pairs": pairs, "missing": missing}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pairs.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def sheet_exit_code(result: dict) -> int:
    """Non-zero when any old wall or floor render has no new partner (the room is optional:
    the reference opened it only around transitions)."""
    return 1 if any(m["surface"] in ("wall", "floor") for m in result["missing"]) else 0
```

The `--old` flag itself is wired in Task 4, together with `--replay`.

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_design_gate_sheets.py`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add tools/design_gate/render_external_display.py tests/test_design_gate_sheets.py
git commit -s -m "design gate: old|new sheets paired by surface, checkpoint and variant (#382)"
```

---

### Task 3: Desk-driven polls come from the display; the seat-QR gate opens with the room start (C-4)

**Files:**
- Modify: `surfaces/external_display/app.py:188-199`
- Modify: `surfaces/external_display/display.py` (new method after `room_mode`, `:184-186`)
- Test: `tests/test_external_display.py` (new test at the end)

**Interfaces:**
- Produces:
  - `ExternalDisplay.seat_qr_gate() -> dict` returns `{"schema": 1, "state": "open"|"closed"}`;
  - the router serves `/wall/control.json`, `/wall/seat_qr_gate.json` and `/wall/room-look.json` from `display.control()`, `display.seat_qr_gate()` and `display.room_look()` when the display has them, else `{}`.

  Task 4's replay display has all three.

- [ ] **Step 1: Write the failing test** (append to `tests/test_external_display.py`)

```python
def test_seat_qr_gate_opens_with_the_room_start():
    shown = ExternalDisplay(None, default_layout())
    client = TestClient(create_app(shown, token=TOKEN))
    # mutant killed: the gate served as {} (the floor then never shows a seat QR at cue 0b)
    assert client.get(f"/wall/seat_qr_gate.json?t={TOKEN}").json() == {"schema": 1, "state": "closed"}
    shown.start()
    assert client.get(f"/wall/seat_qr_gate.json?t={TOKEN}").json() == {"schema": 1, "state": "open"}
    assert client.get(f"/wall/control.json?t={TOKEN}").json() == {}
    assert client.get(f"/wall/room-look.json?t={TOKEN}").json() == {}


def test_router_takes_desk_polls_from_a_display_that_has_them():
    class _Desk(ExternalDisplay):
        def control(self):
            return {"blackout": {"floor": True}}

        def room_look(self):
            return {"floor": {"grid": 1}}
    client = TestClient(create_app(_Desk(None, default_layout()), token=TOKEN))
    # mutant killed: the router hard-codes `dict` for the desk-driven polls
    assert client.get(f"/wall/control.json?t={TOKEN}").json() == {"blackout": {"floor": True}}
    assert client.get(f"/wall/room-look.json?t={TOKEN}").json() == {"floor": {"grid": 1}}
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k "seat_qr_gate or desk_polls"`
Expected: FAIL. `assert {} == {'schema': 1, 'state': 'closed'}` and `assert {} == {'blackout': ...}`.

- [ ] **Step 3: Implement**

`display.py`, after `room_mode()`:

```python
    def seat_qr_gate(self) -> dict:
        """The floor's seat QR codes show from the room start on, as the previous desk
        opened its gate with the start (measurements C-4)."""
        started = any(i.id == START_INTENT for i in self.intents())
        return {"schema": 1, "state": "open" if started else "closed"}
```

`app.py`, replace the three desk lines in `polls` with:

```python
        # Driven from the desk; a display that knows them answers, else the pages keep
        # their defaults.
        "/wall/control.json": getattr(display, "control", dict),
        "/wall/seat_qr_gate.json": getattr(display, "seat_qr_gate", dict),
        "/wall/room-look.json": getattr(display, "room_look", dict),
```

Also update the module docstring line at `app.py:14-15`: "`/wall/control.json` and `/wall/room-look.json` (empty unless the display provides them) and `/wall/seat_qr_gate.json` (open from the room start)".

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py surfaces/external_display/tests/test_external_display_surface.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/app.py surfaces/external_display/display.py tests/test_external_display.py
git commit -s -m "external display: seat-QR gate opens with the room start; desk polls from the display (#382)"
```

---

### Task 4: Replay mode, rendering the new pages from the reference run's recorded payloads

No existing tool serves recorded payloads to the pages. Hence one new module: `tools/design_gate/replay_source.py`. Everything else reuses `create_app`, the variants of Task 1 and the sheets of Task 2.

The reference run's `behaviour.jsonl` has one JSON row per poll: `{"checkpoint", "source", "kind": "poll", "data", ...}`. The sources are `wand.json` (the wall state), `cue.json` (`{at, index, schema}`), `room_mode.json`, `seats.json`, `control.json`, `seat_qr_gate.json` and `room-look.json`. Its `wand.json` has no `cue_milestones` (a port-only field), its posters point at `/wall/plakat/<nn>`, and `generated_at` is the server clock in seconds.

**Files:**
- Create: `tools/design_gate/replay_source.py`
- Modify: `tools/design_gate/render_external_display.py`: `render_replay()`, `_serve()`, `_shoot()`, and CLI flags `--replay`, `--checkpoint`, `--variants`, `--old`
- Test: `tests/test_design_gate_replay.py` (new)
- Test: `tests/test_design_gate_render_wiring.py` (the fake page gains `clock` and `full_page`)

**Interfaces:**
- **Order: execute this task after Tasks 7 and 8.** It reads the `grid_fade` flag of Task 7 and `cue_payload` of Task 8.
- Consumes:
  - `variant_viewport`, `wall_variants`, `SETTLE_MS` (Task 1);
  - `pair_renders`, `sheet_exit_code` (Task 2);
  - `cue_payload(intents, layout)` (Task 8);
  - `render.room_mode(...)["grid_fade"]` (Task 7).
- Produces:
  - `ReplayError(Exception)`;
  - `load_recording(path: Path) -> dict[str, dict[str, object]]` (checkpoint → source → last polled body);
  - `checkpoint_clock_ms(wall_state: dict) -> int | None`;
  - `RecordedDisplay(bodies: dict, layout: Layout, *, poster_png: bytes)`, with the methods the router calls;
  - `render_replay(out_dir, instance_dir, recording, checkpoints=None, variants=None, wait_ms=SETTLE_MS, open_browser=_chromium) -> list[Path]`, which writes `<out_dir>/<surface>/<checkpoint>__<variant>.png`.

- [ ] **Step 1: Write the failing tests** (`tests/test_design_gate_replay.py`)

```python
"""Replay: the new pages drawn from the reference run's recorded payloads (#382)."""
from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.external_display.app import create_app
from surfaces.external_display.layout import Layout
from tools.design_gate import render_external_display as rx
from tools.design_gate import replay_source as rs

REPO = Path(__file__).resolve().parents[1]
LAYOUT = Layout.from_dict(json.loads(
    (REPO / "instances/example-workshop/content/external-display/layout.json").read_text("utf-8")))
WALL = {"schema": 1, "generated_at": 1765000000.5, "groups": [
    {"table": "01", "poster": {"src": "/wall/plakat/01?v=2", "title": "x", "w": 3, "h": 4}}],
    "feedback_wall": {"posters": [{"table": "01", "src": "/wall/plakat/01?v=2"}]},
    "room_cue_index": 4}


def _rows(tmp_path):
    rows = [
        {"checkpoint": "2", "source": "wand.json", "kind": "poll", "data": {"schema": 1}},
        {"checkpoint": "2", "source": "wand.json", "kind": "poll", "data": WALL},
        {"checkpoint": "2", "source": "cue.json", "kind": "poll", "data": {"at": 1, "index": 4, "schema": 1}},
        {"checkpoint": "2", "source": "room_mode.json", "kind": "poll",
         "data": {"mode": "transition", "label_key": "room.crossing", "colour": "#4A3ABF"}},
        {"checkpoint": "2", "source": "seat_qr_gate.json", "kind": "poll", "data": {"schema": 1, "state": "open"}},
        {"checkpoint": "2", "source": "wall", "kind": "probe", "data": {"overlay": True}},
        {"checkpoint": "3", "source": "cue.json", "kind": "poll", "data": {"index": 5}},
    ]
    path = tmp_path / "behaviour.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_load_recording_keeps_the_last_poll_per_checkpoint_and_source(tmp_path):
    rec = rs.load_recording(_rows(tmp_path))
    # mutant killed: the first poll kept (a page mid-transition)
    assert rec["2"]["wand.json"] == WALL
    assert "wall" not in rec["2"]          # probes are not payloads


def test_checkpoint_without_wall_state_is_an_error(tmp_path):
    rec = rs.load_recording(_rows(tmp_path))
    with pytest.raises(rs.ReplayError, match="3"):
        rs.RecordedDisplay(rec["3"], LAYOUT, poster_png=b"png", checkpoint="3")


def test_recorded_display_serves_the_recorded_bodies_through_the_router(tmp_path):
    rec = rs.load_recording(_rows(tmp_path))
    shown = rs.RecordedDisplay(rec["2"], LAYOUT, poster_png=b"\x89PNG", checkpoint="2")
    client = TestClient(create_app(shown, token="tok"))
    state = client.get("/wall/state.json?t=tok").json()
    # mutant killed: the old poster route left in place (every poster a broken image)
    assert state["groups"][0]["poster"]["src"] == "/wall/poster/01?v=2"
    assert state["feedback_wall"]["posters"][0]["src"] == "/wall/poster/01?v=2"
    # the port-only milestone map, from the instance layout's cue table
    assert state["cue_milestones"]["grid_hidden"] == list(LAYOUT.cues).index("2")
    cue = client.get("/wall/cue.json?t=tok").json()
    assert cue["index"] == 4 and cue["hint"] == LAYOUT.cue_for("2")["hint"]
    mode = client.get("/wall/room_mode.json?t=tok").json()
    assert mode["colour"] == "#4A3ABF" and mode["grid_fade"] is True
    assert client.get("/wall/seat_qr_gate.json?t=tok").json() == {"schema": 1, "state": "open"}
    assert client.get("/wall/control.json?t=tok").json() == {}
    assert client.get("/wall/poster/01?t=tok").content == b"\x89PNG"
    assert client.get("/wall/layout.json?t=tok").json() == LAYOUT.page_geometry()


def test_checkpoint_clock_reads_seconds_or_milliseconds():
    assert rs.checkpoint_clock_ms({"generated_at": 1765000000.5}) == 1765000000500
    assert rs.checkpoint_clock_ms({"generated_at": 1765000000500}) == 1765000000500
    assert rs.checkpoint_clock_ms({}) is None


class _Clock:
    def __init__(self, log):
        self.log = log

    def set_fixed_time(self, ms):
        self.log.append(("clock", ms))


class _Page:
    def __init__(self, log):
        self.log, self.clock = log, _Clock(log)

    def goto(self, url):
        self.log.append(("goto", url))

    def wait_for_timeout(self, ms):
        self.log.append(("wait", ms))

    def screenshot(self, path, full_page=False):
        self.log.append(("shot", Path(path).name, full_page))
        Path(path).write_bytes(b"png")

    def close(self):
        pass


class _Browser:
    def __init__(self):
        self.log, self.viewports = [], []

    def new_page(self, viewport=None):
        self.viewports.append((viewport["width"], viewport["height"]))
        return _Page(self.log)


def test_render_replay_shoots_every_variant_at_the_pinned_clock(tmp_path):
    browser = _Browser()

    @contextmanager
    def fake():
        yield browser
    out = rx.render_replay(tmp_path / "out", REPO / "instances/example-workshop", _rows(tmp_path),
                           checkpoints=["2"], wait_ms=13000, open_browser=fake)
    names = [p.relative_to(tmp_path / "out").as_posix() for p in out]
    variants = rx.wall_variants(LAYOUT)
    assert names == [f"wall/2__{v}.png" for v in variants] + ["floor/2__full.png", "room/2__full.png"]
    # mutant killed: the clock pinned after navigation (timers read the wrong remaining time)
    first_goto = next(i for i, e in enumerate(browser.log) if e[0] == "goto")
    assert browser.log[first_goto - 1] == ("clock", 1765000000500)
    assert ("wait", 13000) in browser.log
    assert ("shot", "2__panorama.png", True) in browser.log
    assert any("&wall=front" in e[1] for e in browser.log if e[0] == "goto")


def test_unknown_checkpoint_exits_2(tmp_path, capsys):
    code = rx.main([str(tmp_path / "out"), "--replay", str(_rows(tmp_path)), "--checkpoint", "nope"])
    assert code == 2
    assert "nope" in capsys.readouterr().err
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_design_gate_replay.py`
Expected: FAIL. `ModuleNotFoundError: No module named 'tools.design_gate.replay_source'`.

- [ ] **Step 3: Implement `tools/design_gate/replay_source.py`**

```python
# CoThinker — design gate: replay a recorded reference run into the new pages (issue #382)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The reference run recorded every poll of the previous pages (`behaviour.jsonl`, one JSON
row per poll: checkpoint, source, kind, data). `RecordedDisplay` answers the new pages'
polls with those bodies, so old and new render the same data. Port-only fields come from
the instance layout: `cue_milestones`, the cue's hint line and the grid-fade flag. The
recorded poster route `/wall/plakat/<nn>` becomes `/wall/poster/<nn>`, served as a
placeholder image (the reference posters stay private)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from shared.surface import ViewIntent
from surfaces.external_display import render as rnd
from surfaces.external_display.display import cue_payload
from surfaces.external_display.layout import Layout

WALL_SOURCE = "wand.json"
OLD_POSTER = re.compile(r"^/wall/plakat/")


class ReplayError(Exception):
    """A checkpoint the recording cannot draw."""


def load_recording(path: Path) -> dict:
    """{checkpoint: {source: body}}: the last poll of each source at each checkpoint."""
    out: dict = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") != "poll":
            continue
        out.setdefault(str(row.get("checkpoint")), {})[str(row.get("source"))] = row.get("data")
    return out


def checkpoint_clock_ms(wall_state: dict):
    """The recorded server clock in ms (the previous server wrote seconds)."""
    at = wall_state.get("generated_at") if isinstance(wall_state, dict) else None
    if isinstance(at, bool) or not isinstance(at, (int, float)):
        return None
    return round(at * 1000) if at < 1e11 else round(at)


def _poster_src(poster):
    if isinstance(poster, dict) and isinstance(poster.get("src"), str):
        return {**poster, "src": OLD_POSTER.sub("/wall/poster/", poster["src"])}
    return poster


class RecordedDisplay:
    """What `create_router` needs from a display, answered from one checkpoint's bodies."""

    def __init__(self, bodies: dict, layout: Layout, *, poster_png: bytes, checkpoint: str = "") -> None:
        if not isinstance(bodies.get(WALL_SOURCE), dict):
            raise ReplayError(f"checkpoint {checkpoint!r}: no recorded wall state")
        self.layout, self._bodies, self._poster = layout, bodies, poster_png
        self.colours: dict = {}
        index = (bodies.get("cue.json") or {}).get("index")
        if index is None:
            index = bodies[WALL_SOURCE].get("room_cue_index")
        phases = list(layout.cues)
        if not isinstance(index, int) or not 0 <= index < len(phases):
            raise ReplayError(f"checkpoint {checkpoint!r}: cue index {index!r} not in the layout's cue table")
        self._bar = [ViewIntent(id=rnd.PHASE_BAR, block="replay", kind="status", audience="room",
                                payload={"current": phases[index],
                                         "phases": [{"id": p} for p in phases]})]

    def wall_state(self) -> dict:
        state = dict(self._bodies[WALL_SOURCE])
        state.setdefault("cue_milestones", rnd.cue_state(self._bar, self.layout)["milestones"])
        state["groups"] = [dict(g, poster=_poster_src(g.get("poster"))) if isinstance(g, dict) else g
                           for g in state.get("groups") or []]
        fw = state.get("feedback_wall")
        if isinstance(fw, dict) and isinstance(fw.get("posters"), list):
            state["feedback_wall"] = {**fw, "posters": [_poster_src(p) for p in fw["posters"]]}
        return state

    def page_layout(self) -> dict:
        return self.layout.page_geometry()

    def cue(self) -> dict:
        return cue_payload(self._bar, self.layout)

    def room_mode(self) -> dict:
        body = dict(self._bodies.get("room_mode.json") or {"mode": "work"})
        if rnd.room_mode(self._bar, self.layout).get("grid_fade"):
            body["grid_fade"] = True
        return body

    def projection(self) -> dict:
        return {"timer": None, "graph": None, "status": [], "share": None, "now_ms": 0}

    def floor_seats(self) -> dict:
        return dict(self._bodies.get("seats.json") or {})

    def control(self) -> dict:
        return dict(self._bodies.get("control.json") or {})

    def seat_qr_gate(self) -> dict:
        return dict(self._bodies.get("seat_qr_gate.json") or {})

    def room_look(self) -> dict:
        return dict(self._bodies.get("room-look.json") or {})

    def poster_bytes(self, nn: str):
        return self._poster if re.fullmatch(r"\d{2}", nn or "") else None

    def start(self, person: str = "") -> None:
        return None
```

`rnd.PHASE_BAR` is the phase-bar intent id already used by `render.cue_state`. Check its name with `grep -n "^PHASE_BAR" surfaces/external_display/render.py`. If the constant is named differently, use that name; do not add a second one.

- [ ] **Step 4: Implement the renderer side** (in `render_external_display.py`)

```python
@contextmanager
def _serve(app):
    import uvicorn
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def _shoot(browser, base: str, surface: str, variant: str, layout, path: Path, *,
           token: str, wait_ms: int, clock_ms=None) -> Path:
    from tools.design_gate.viewport import variant_viewport
    width, height, full_page, query = variant_viewport(surface, variant, layout)
    page = browser.new_page(viewport={"width": width, "height": height})
    if clock_ms is not None:
        page.clock.set_fixed_time(clock_ms)    # before navigation: timers read the recorded time
    page.goto(f"{base}/{surface}?t={token}{query}")
    page.wait_for_timeout(wait_ms)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=full_page)
    page.close()
    print(f"wrote {path} ({width}x{height})", flush=True)
    return path


PLACEHOLDER_POSTER = REPO / "surfaces" / "guest_view" / "static" / "states" / "poster-01.png"


def render_replay(out_dir: Path, instance_dir: Path | None, recording: Path,
                  checkpoints: list[str] | None = None, variants: list[str] | None = None,
                  wait_ms: int = SETTLE_MS, open_browser=_chromium) -> list[Path]:
    """Every checkpoint of a recorded reference run, drawn by the new pages: the wall in
    every variant, the floor and the room, as `<surface>/<checkpoint>__<variant>.png`."""
    from shared import instance as instance_mod
    from surfaces.external_display import __main__ as launcher
    from surfaces.external_display.app import create_app
    from surfaces.external_display.layout import load_layout
    from tools.design_gate import replay_source as rs
    from tools.design_gate.viewport import wall_variants

    instance = instance_mod.load(instance_dir) if instance_dir else None
    layout = load_layout(instance)
    rec = rs.load_recording(recording)
    wanted = checkpoints or list(rec)
    for cp in wanted:
        if cp not in rec:
            raise rs.ReplayError(f"checkpoint {cp!r} is not in {recording}")
    icons = instance.root / "content" / "external-display" / "icons" if instance else None
    shots = [("wall", v) for v in (variants or wall_variants(layout))] + [("floor", "full"), ("room", "full")]
    written = []
    with open_browser() as browser:
        for cp in wanted:
            shown = rs.RecordedDisplay(rec[cp], layout, poster_png=PLACEHOLDER_POSTER.read_bytes(),
                                       checkpoint=cp)
            clock = rs.checkpoint_clock_ms(rec[cp][rs.WALL_SOURCE])
            app = create_app(shown, token=launcher.TOKEN, instance=instance, icons_dir=icons)
            with _serve(app) as base:
                for surface, variant in shots:
                    written.append(_shoot(browser, base, surface, variant, layout,
                                          out_dir / surface / f"{cp}__{variant}.png",
                                          token=launcher.TOKEN, wait_ms=wait_ms, clock_ms=clock))
    return written
```

In `main`, add these arguments and the branch before the states path:

```python
    ap.add_argument("--replay", type=Path, help="a reference run's behaviour.jsonl: draw its recorded payloads")
    ap.add_argument("--checkpoint", action="append", help="replay only this checkpoint (repeatable)")
    ap.add_argument("--variants", help="comma-separated wall variants (default: full, every segment, panorama)")
    ap.add_argument("--old", type=Path, help="the reference run directory (manifest.json): write old|new sheets")
    ...
    if args.replay:
        from tools.design_gate.replay_source import ReplayError
        try:
            render_replay(args.out, args.instance, args.replay, args.checkpoint,
                          args.variants.split(",") if args.variants else None, args.wait_ms)
        except ReplayError as e:
            print(f"replay: {e}", file=sys.stderr)
            return 2
        if args.old:
            result = pair_renders(args.old, args.out, args.out / "sheets")
            print(f"wrote {len(result['pairs'])} sheets, {len(result['missing'])} without partner")
            return sheet_exit_code(result)
        return 0
```

Add `import sys` at the top. Update the module docstring usage line:

```
python3 -m tools.design_gate.render_external_display [OUT_DIR] [--instance DIR]
    [--state NAME ...] [--wait-ms N] [--no-sheet]
    [--replay behaviour.jsonl [--checkpoint NAME ...] [--variants a,b] [--old RUN_DIR]]
```

In `render_states`, change `page.screenshot(path=str(path))` to `page.screenshot(path=str(path), full_page=False)`, and update `tests/test_design_gate_render_wiring.py::_FakePage.screenshot` to `def screenshot(self, path, full_page=False): Path(path).write_bytes(b"png")`.

- [ ] **Step 5: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_design_gate_replay.py tests/test_design_gate_render_wiring.py tests/test_design_gate_sheets.py`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add tools/design_gate/replay_source.py tools/design_gate/render_external_display.py tests/test_design_gate_replay.py tests/test_design_gate_render_wiring.py
git commit -s -m "design gate: replay a recorded reference run into the new pages, with old|new sheets (#382)"
```

---

### Task 5: A wall's metres span its last segment (measurements §1-3, A-11, B-2…B-6, C-9)

The previous helpers map a wall's whole metres width onto its **last** segment's pixels: the front wall's 8.23 m over the 1635 px front segment, 198.66 px/m, with no shift. The port uses `segment_px / px_per_m` and subtracts the strip as `shiftM`. This moves the front timer, the Wi-Fi QR, the goodbye plates, the grid pitch and the legend.

**Files:**
- Create: `surfaces/external_display/static/wall-metres.js` (pure, imports only `wall-separators.js`)
- Modify: `surfaces/external_display/static/wall-config.js:4`, `:13-71`
- Modify: `surfaces/external_display/static/page-layout.js:15-37` (drop `segmentsM`, `zoneShifted`)
- Modify: `surfaces/external_display/static/room-grid.js:185`
- Modify: `surfaces/external_display/PROVENANCE.toml` (new row for `wall-metres.js`; sha256 for the three changed files)
- Test: `surfaces/external_display/tests/test_external_display_wall_metres.py` (new)
- Test: `tests/test_external_display.py:527-533` (comment wording only, see Step 4)

**Interfaces:**
- Produces:
  - `segmentsMOf(geometry, extra?) -> {segmentName: {width, height, wall, ...extra}}`;
  - `wallBoxes(geometry) -> {allM, endWalls, timerWallsM, timerLayout, timerBoxes, wifiWallsM, wifiBoxes, goodbyeQrCentresS(startS), goodbyeQrBoxes(startS), obstacleWallsM, obstacleBoxes}`;
  - `WIFI_QR_SIZE_M = 1.2`, `GOODBYE_QR_GAP_M = 0.1`.

  `geometry` is `/wall/layout.json` (`Layout.page_geometry()`).

- [ ] **Step 1: Write the failing test** (`surfaces/external_display/tests/test_external_display_wall_metres.py`)

```python
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_wall_metres.py

A wall's metres span its last segment, as the previous pages did (measurements §1-3): with the
reference room's numbers the front timer lands where the reference run's DOM probe saw it."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

PPM = 233.3
REFERENCE = {
    "px_per_m": PPM, "reference_h_px": 1050, "hint_t_m": 0.6,
    "walls": [{"name": "strip", "width": 284, "height": 1000},
              {"name": "front", "width": 1635, "height": 1000},
              {"name": "right", "width": 3710, "height": 1050},
              {"name": "back", "width": 1920, "height": 1000},
              {"name": "left", "width": 3500, "height": 1050}],
    "physical": {
        "front": {"segment": "front", "first_segment": "strip", "width_m": 8.23, "height_m": 4.29,
                  "shift_m": 284 / PPM},
        "right": {"segment": "right", "first_segment": "right", "width_m": 15.90, "height_m": 4.50, "shift_m": 0},
        "back": {"segment": "back", "first_segment": "back", "width_m": 8.23, "height_m": 4.29, "shift_m": 0,
                 "door": {"s0": 3.515, "s1": 4.715}},
        "left": {"segment": "left", "first_segment": "left", "width_m": 15.00, "height_m": 4.50, "shift_m": 0,
                 "stairs": {"s0": 0.0, "s1": 1.35}}},
    "timer": {"walls": ["front", "back"],
              "positions": {"front": {"s": 1.75, "t": 1.05}, "back": {"s": 1.7575, "t": 1.05}}},
}


def _boxes():
    script = (f'import {{ wallBoxes }} from "{(STATIC / "wall-metres.js").as_uri()}";'
              f"const b = wallBoxes({json.dumps(REFERENCE)});"
              "console.log(JSON.stringify({timer: b.timerBoxes, wifi: b.wifiBoxes,"
              " goodbye: b.goodbyeQrBoxes(1.4), obstacles: b.obstacleBoxes, front: b.allM.front}));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_front_timer_where_the_reference_probe_saw_it():
    # reference DOM probe at cue 5: x = 631.661, y = 244.755 (measurements §1-3)
    # mutant killed: segment_px / px_per_m with the strip subtracted (x = 408.3)
    front, back = _boxes()["timer"]
    assert front["name"] == "front"
    assert front["x"] == pytest.approx(631.66, abs=0.05)
    assert front["y"] == pytest.approx(244.76, abs=0.05)
    assert back["x"] == pytest.approx(6039.0, abs=0.05)


def test_front_wifi_plate_and_goodbye_plates():
    b = _boxes()
    # mutant killed: centre 960.0 / side 279.7 and plates 466.6 / 769.9 of the shifted mapping
    assert b["wifi"][0]["x"] == pytest.approx(1101.5, abs=0.1)
    assert b["wifi"][0]["sizePx"] == pytest.approx(238.4, abs=0.1)
    assert [g["x"] for g in b["goodbye"]] == pytest.approx([681.3, 939.6], abs=0.1)
    assert b["goodbye"][0]["sizePx"] == pytest.approx(238.4, abs=0.1)


def test_back_door_and_front_metres_table():
    b = _boxes()
    door = [o for o in b["obstacles"] if o["kind"] == "door"][0]
    assert door["x0"] == pytest.approx(5629 + 3.515 * 1920 / 8.23, abs=0.05)
    # the metres table the grid and the legend read: whole wall, no shift
    # mutant killed: width 1635 / 233.3 = 7.01 m with shiftM 1.217 (grid pitch 233.3 instead of 198.66)
    assert b["front"] == {"width": 8.23, "height": 4.29, "wall": "front"}


def test_no_page_subtracts_a_strip_shift_any_more():
    for name in ("wall-config.js", "room-grid.js", "page-layout.js"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert "shiftM" not in text and "zoneShifted" not in text, name
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q surfaces/external_display/tests/test_external_display_wall_metres.py`
Expected: FAIL. node exits non-zero with `Cannot find module .../wall-metres.js` (`CalledProcessError`), and the source test fails on `shiftM` in `wall-config.js`.

- [ ] **Step 3: Create `surfaces/external_display/static/wall-metres.js`**

```js
// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Metres onto panorama pixels, from the room the pages receive (/wall/layout.json). As on the
// previous pages, a physical wall's metres span its LAST segment: a wall made of a strip and a
// front segment maps its whole width onto the front segment, the strip carries no metres.
import { phaseTimerBoxes, wifiQrBoxes, doorStairBoxes } from "./wall-separators.js";

export const WIFI_QR_SIZE_M = 1.2;
export const GOODBYE_QR_GAP_M = 0.1;

export function segmentsMOf(geometry, extra) {
  const out = {};
  for (const [wall, p] of Object.entries(geometry.physical)) {
    out[p.segment] = { width: p.width_m, height: p.height_m, wall, ...(extra ? extra(wall, p) : {}) };
  }
  return out;
}

export function wallBoxes(geometry) {
  const walls = geometry.walls;
  const allM = segmentsMOf(geometry);
  const endWalls = geometry.timer.walls.filter((name) => allM[name]);
  const timerWallsM = Object.fromEntries(
    endWalls.map((name) => [name, { width: allM[name].width, height: allM[name].height }]));
  const timerLayout = {
    positions: Object.fromEntries(endWalls.map((name) => [name, { ...geometry.timer.positions[name] }])),
    ring_radius: 0.14,
    digits_height: 0.22,
    max_height: 0.30,
  };
  // the QR plate on each end wall: centred; the second end wall's sits just under the hint line
  const wifiWallsM = Object.fromEntries(endWalls.map((name, i) => {
    const m = allM[name];
    const plate = { width: m.width, height: m.height, centerS: m.width / 2 };
    return [name, i === 0 ? plate : { ...plate, centerT: geometry.hint_t_m + 0.075, sizeM: 0.9 }];
  }));
  const goodbyeQrCentresS = (startS) => {
    const half = WIFI_QR_SIZE_M / 2;
    return [startS + half, startS + WIFI_QR_SIZE_M + GOODBYE_QR_GAP_M + half];
  };
  const goodbyeQrBoxes = (startS) => {
    const first = endWalls[0];
    if (!first) return [];
    return goodbyeQrCentresS(startS).map((centerS) =>
      wifiQrBoxes(walls, { [first]: { ...wifiWallsM[first], centerS } }, WIFI_QR_SIZE_M)[0]);
  };
  const obstacleWallsM = Object.fromEntries(
    Object.entries(segmentsMOf(geometry, (wall, p) => ({ door: p.door, stairs: p.stairs })))
      .filter(([, m]) => m.door || m.stairs)
      .map(([name, m]) => [name, { width: m.width, door: m.door, stairs: m.stairs }]));
  return {
    allM, endWalls, timerWallsM, timerLayout,
    timerBoxes: phaseTimerBoxes(walls, timerWallsM, timerLayout),
    wifiWallsM, wifiBoxes: wifiQrBoxes(walls, wifiWallsM, WIFI_QR_SIZE_M),
    goodbyeQrCentresS, goodbyeQrBoxes, obstacleWallsM,
    obstacleBoxes: doorStairBoxes(walls, obstacleWallsM),
  };
}
```

- [ ] **Step 4: Use it in the pages**

`wall-config.js`: replace line 4 with

```js
import { LAYOUT, PX_PER_M, WALLS as LAYOUT_WALLS } from "./page-layout.js";
import { wallBoxes, WIFI_QR_SIZE_M as QR_M, GOODBYE_QR_GAP_M as QR_GAP_M } from "./wall-metres.js";
```

Keep line 2's `wall-separators.js` import as `import { separatorPositions } from "./wall-separators.js";`. Then replace lines 13–71 (from the comment "Every metres table below…" through `OBSTACLE_BOXES`) with:

```js
// Every metres table below comes from the layout; a physical wall is keyed by its last
// segment and its metres span that segment (wall-metres.js).
const BOXES = wallBoxes(LAYOUT);

export const TIMER_WALLS_M = BOXES.timerWallsM;
export const TIMER_LAYOUT = BOXES.timerLayout;
export const TIMER_BOXES = BOXES.timerBoxes;
export const WIFI_WALLS_M = BOXES.wifiWallsM;
export const WALL_SIZES_M = BOXES.allM;
export const WIFI_QR_SIZE_M = QR_M;
export const WIFI_QR_BOXES = BOXES.wifiBoxes;

export const GOODBYE_QR_START_S_M_DEFAULT = 1.4;
export const GOODBYE_QR_GAP_M = QR_GAP_M;
export const goodbyeQrCentresS = BOXES.goodbyeQrCentresS;
export const goodbyeQrBoxes = BOXES.goodbyeQrBoxes;
export const NEWSLETTER_QR_FRONT_S_M = goodbyeQrCentresS(GOODBYE_QR_START_S_M_DEFAULT);

export function termGrowthExtraPx(weight, cfg) {
  const step = cfg.TERM_WEIGHT_STEP_PX * cfg.TERM_GROWTH_FACTOR;
  const cap = cfg.TERM_WEIGHT_CAP_PX * cfg.TERM_GROWTH_FACTOR;
  return Math.min(cap, step * Math.max(0, (weight || 0) - 1));
}
export const GOODBYE_QR_ITEMS = LAYOUT.goodbye_items;
export const GOODBYE_QR_BOXES = goodbyeQrBoxes(GOODBYE_QR_START_S_M_DEFAULT);

export const OBSTACLE_WALLS_M = BOXES.obstacleWallsM;
export const OBSTACLE_BOXES = BOXES.obstacleBoxes;
```

The remaining code (`WALLS`, `REFERENCE_W`, `SEPARATOR_X`, `WALL_CONFIG` with `PX_PER_M`) stays.

`page-layout.js`:
- Delete lines 15–37 (`SEGMENT_PX`, the comment, `segmentsM`, `zoneShifted`).
- First run `grep -rn "segmentsM\|zoneShifted\|SEGMENT_PX" surfaces/external_display/static`. Expected: only the lines being removed and `wall-metres.js`'s `segmentsMOf`.

`room-grid.js:185`: `const x = x0 + sM * sScale;`. Then fix the comment above that line if it names the shift.

`tests/test_external_display.py:527-528`: the comment "the front's timer, QR plates and goodbye codes lose the strip's metre" no longer holds. Change it to "the strip and front are one wall; its metres span the front segment (wall-metres.js)". The asserted `physical` values stay; Task 9 changes them.

- [ ] **Step 5: PROVENANCE**

Add a row:

```toml
[[file]]
path = "surfaces/external_display/static/wall-metres.js"
sha256 = "<output of the command below>"
reviewed = true
note = "metres onto segment pixels as the previous wall-config.js did by hand: a wall's metres span its last segment; computed from the layout the pages receive"
```

Get the hash with `python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" surfaces/external_display/static/wall-metres.js`. Recompute the same way for `wall-config.js`, `page-layout.js` and `room-grid.js`, and replace their `sha256`. Append to their notes "; metres span the last segment, no strip shift (#382)".

- [ ] **Step 6: Run and confirm pass**

Run: `python3 -m pytest -q surfaces/external_display/tests/test_external_display_wall_metres.py tests/test_external_display.py`
Expected: PASS (all). `test_static_files_listed_and_clean` passes because `wall-metres.js` is reached from `wall-config.js`.

- [ ] **Step 7: Commit**

```bash
git add surfaces/external_display/static/wall-metres.js surfaces/external_display/static/wall-config.js surfaces/external_display/static/page-layout.js surfaces/external_display/static/room-grid.js surfaces/external_display/PROVENANCE.toml surfaces/external_display/tests/test_external_display_wall_metres.py tests/test_external_display.py
git commit -s -m "external display: a wall's metres span its last segment, as before (#382)"
```

---

### Task 6: Optional explicit segment height (E-12)

The reference walls are 1000 px and 1050 px high; `height_m × px_per_m` gives 1000.857 and 1049.85. A `walls_px` entry may name its height: `["front", 1635, 1000]`.

**Files:**
- Modify: `surfaces/external_display/layout.py:214` (parse), `:402-415` (`page_geometry`), the `Layout` dataclass (new field `segment_heights_px: tuple = ()`, holding `(segment, px)` pairs, the same frozen-tuple style as `goodbye_items`)
- Modify: `surfaces/external_display/PROVENANCE.toml` (layout.py sha256 and note)
- Test: `tests/test_external_display.py` (new test)

**Interfaces:**
- Produces: `Layout.segment_heights_px: tuple[tuple[str, float], ...]` (segment → px pairs, only for segments that state one). `page_geometry()["walls"][i]["height"]` uses it when present.

- [ ] **Step 1: Write the failing test**

```python
def test_a_segment_may_state_its_own_pixel_height():
    data = json.loads(json.dumps(layout_mod._DEFAULT))
    data["px_per_m"] = 233.3
    data["walls_m"]["front"]["height"] = 4.29
    data["walls_px"][0] = ["front", 800, 1000]
    walls = Layout.from_dict(data).page_geometry()["walls"]
    # mutant killed: the stated height ignored (1000.857 px from 4.29 m x 233.3)
    assert walls[0]["height"] == 1000
    assert walls[1]["height"] == round(4.0 * 233.3, 6)      # no stated height: from the metres
    data["walls_px"][0] = ["front", 800, "tall"]
    with pytest.raises(LayoutError):
        Layout.from_dict(data)
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k own_pixel_height`
Expected: FAIL. `ValueError: too many values to unpack` from `for n, w in ...` at `layout.py:214`.

- [ ] **Step 3: Implement**

In `from_dict`, replace line 214 with:

```python
        walls_px, segment_heights = [], {}
        for entry in _need(data, "walls_px", list):
            if not isinstance(entry, (list, tuple)) or len(entry) not in (2, 3):
                raise LayoutError("layout: a walls_px entry is [name, width] or [name, width, height]")
            walls_px.append((str(entry[0]), _number(entry[1], "walls_px")))
            if len(entry) == 3:
                segment_heights[str(entry[0])] = _number(entry[2], "walls_px")
        walls_px = tuple(walls_px)
```

Pass `segment_heights_px=tuple(segment_heights.items())` to `cls(...)`, and add the dataclass field after `goodbye_items`:

```python
    segment_heights_px: tuple = ()                      # ((segment, px), ...) when stated
```

In `page_geometry`, add `stated = dict(self.segment_heights_px)` next to `width_of = …`. Then replace the `walls.append(...)` line with:

```python
            height = stated.get(name, round(height_m * ppm, 6))
            walls.append({"name": name, "width": width, "height": height})
```

`_number` already raises `LayoutError` for a non-number; check this with `grep -n "def _number" -A6 surfaces/external_display/layout.py`.

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py tests/test_design_gate_viewport.py`
Expected: PASS.

- [ ] **Step 5: PROVENANCE and commit.** Update the `layout.py` row's sha256 and append "; optional explicit segment pixel height (#382)" to its note.

```bash
git add surfaces/external_display/layout.py surfaces/external_display/PROVENANCE.toml tests/test_external_display.py
git commit -s -m "external display layout: optional explicit segment pixel height (#382)"
```

---

### Task 7: The grid fades at the cue table's grid milestone, not at one instance's label key (C-3)

`floor.js:50`, `:712` and `wall.js:3160`, `:3216` start the grid fade only for the reference instance's label key `room.timeTravel`. The example's cue-2 key is `room.crossing`, so its grid is cut without the 8 s fade. The previous behaviour is "the cue-2 transition fades the grid". The cue table already names that cue as the `grid_hidden` milestone.

`floor.js:713`'s `backPresent` line duplicates the `feedback_ring` milestone path at `floor.js:479`. It is removed with the literal.

**Files:**
- Modify: `surfaces/external_display/render.py:244-265` (`room_mode`)
- Create: `surfaces/external_display/static/room-mode-cues.js`
- Modify: `surfaces/external_display/static/floor.js:1-19` (import), `:49-54`, `:703-714`
- Modify: `surfaces/external_display/static/wall.js` (import block), `:3157-3163`, `:3215-3216`
- Modify: `surfaces/external_display/PROVENANCE.toml`
- Test: `tests/test_external_display.py`, `surfaces/external_display/tests/test_external_display_room_mode_cues.py` (new)

**Interfaces:**
- Produces:
  - the `room_mode()` dict gains `"grid_fade": True` at the cue that is the layout's `grid_hidden` milestone, for cue-table transitions only;
  - `isGridFadeMode(mode) -> boolean` in `room-mode-cues.js`.
- Task 4's `RecordedDisplay.room_mode` reads `grid_fade` from `rnd.room_mode`.

- [ ] **Step 1: Write the failing tests**

`tests/test_external_display.py`:

```python
def test_the_grid_milestone_transition_carries_the_grid_fade():
    example = load_layout(load_instance(REPO / "instances" / "example-workshop"))
    phases = list(example.cues)
    at = lambda p: room_mode([_bar(phases, p)], example)  # noqa: E731
    # mutant killed: no flag, so the pages fall back to a label literal the example never uses
    assert at("2")["grid_fade"] is True and at("2")["label_key"] == "room.crossing"
    assert "grid_fade" not in at("4") and "grid_fade" not in at("7")
    explicit = [_bar(phases, "2"), _intent("room:mode", "status",
                                           {"mode": "transition", "label_key": "room.other"})]
    assert "grid_fade" not in room_mode(explicit, example)    # a desk mode is not the cue's
```

`surfaces/external_display/tests/test_external_display_room_mode_cues.py`:

```python
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_room_mode_cues.py"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _fade(mode) -> bool:
    script = (f'import {{ isGridFadeMode }} from "{(STATIC / "room-mode-cues.js").as_uri()}";'
              f"console.log(JSON.stringify(isGridFadeMode({json.dumps(mode)})));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script],
                                     capture_output=True, text=True, check=True).stdout)


def test_grid_fades_on_the_flag_whatever_the_label():
    assert _fade({"mode": "transition", "label_key": "room.crossing", "grid_fade": True}) is True
    assert _fade({"mode": "transition", "label_key": "room.crossing"}) is False
    assert _fade({"mode": "work", "grid_fade": True}) is False
    assert _fade(None) is False


def test_no_page_keys_the_grid_on_an_instance_label():
    # mutant killed: the label literal kept next to the flag
    for name in ("floor.js", "wall.js"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert "timeTravel" not in text and "backPresent" not in text, name
        assert "isGridFadeMode" in text, name
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k grid_milestone surfaces/external_display/tests/test_external_display_room_mode_cues.py`
Expected: FAIL. `KeyError: 'grid_fade'`; node `Cannot find module .../room-mode-cues.js`; `timeTravel` found in `floor.js`.

- [ ] **Step 3: Implement**

`render.py`, in `room_mode`, replace the cue-table branch:

```python
    cue = cue_state(intents, layout)
    if cue["phase"] is not None:
        found = _transition(layout.cue_for(cue["phase"]).get("room_mode"), colours)
        if found is not None:
            if cue["phase"] == layout.milestone("grid_hidden"):
                found["grid_fade"] = True      # the pages fade the grid at this transition
            return found
    return dict(ROOM_MODE_WORK)
```

Update the docstring: "…`grid_fade` is set at the cue that is the layout's `grid_hidden` milestone."

`surfaces/external_display/static/room-mode-cues.js`:

```js
// CoThinker — surfaces/external_display. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Which room mode starts the grid's fade: the transition the cue table marks with `grid_fade`
// (the layout's grid_hidden milestone), whatever its label (instance content).
export function isGridFadeMode(mode) {
  return !!(mode && mode.mode === "transition" && mode.grid_fade === true);
}
```

`floor.js`:
- add `import { isGridFadeMode } from "./room-mode-cues.js";` to the import block;
- line 50: `if (gridFaded || !isGridFadeMode(mode)) return;`;
- replace lines 703–714 (the `roomModeKey` comment and function, and `applyRoomMode`) with:

```js
function applyRoomMode(mode) {
  fadeGridOnTimeTravel(mode);
  if (isGridFadeMode(mode)) hideGridPastTimeTravel();
  // the feedback circle follows the feedback_ring milestone (applyWallState)
}
```

First run `grep -n "roomModeKey" surfaces/external_display/static/floor.js`. Expected: only these lines.

`wall.js`:
- add `import { isGridFadeMode } from "./room-mode-cues.js";`;
- line 3160: `if (gridFaded || !isGridFadeMode(mode)) return;`;
- lines 3215–3216: replace `const key = roomModeKey(mode.label_key); if (key === "timeTravel") hideGridPastTimeTravel();` with `if (isGridFadeMode(mode)) hideGridPastTimeTravel();`.

Keep `roomModeKey` in `wall.js` if other lines use it (`grep -n "roomModeKey" surfaces/external_display/static/wall.js`).

- [ ] **Step 4: PROVENANCE.** Add a row for `room-mode-cues.js`, with note "which transition fades the grid: the cue table's grid milestone, not an instance label (#382)". Update sha256 for `floor.js`, `wall.js` and `render.py`, and append "; grid fade keyed on the cue table (#382)" to their notes.

- [ ] **Step 5: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py surfaces/external_display/tests`
Expected: PASS. `cue_and_room_mode` still passes: it compares `label_key` only.

- [ ] **Step 6: Commit**

```bash
git add surfaces/external_display/render.py surfaces/external_display/static/room-mode-cues.js surfaces/external_display/static/floor.js surfaces/external_display/static/wall.js surfaces/external_display/PROVENANCE.toml tests/test_external_display.py surfaces/external_display/tests/test_external_display_room_mode_cues.py
git commit -s -m "external display: the grid fades at the cue table's grid milestone (#382)"
```

---

### Task 8: The goodbye headline at the goodbye cue (A-9)

The previous page's cue table showed "goodbye" at index 11 (cue 9), while the server's hint key stayed "feedback". The port's `/wall/cue.json` returns the layout cue's hint ("feedback"), which overrides the page's own `wall.goodbye` fallback (`wall.js:376-377`, `:2198`).

**Files:**
- Modify: `surfaces/external_display/display.py:150-161`
- Test: `tests/test_external_display.py`

**Interfaces:**
- Produces: the module-level `cue_payload(intents, layout) -> dict` in `display.py`, used by `ExternalDisplay.cue()` and by Task 4's `RecordedDisplay.cue()`. It returns `{}` without a phase bar, and `{"index", "hint"?}` otherwise. `hint` is `"goodbye"` from the layout's `goodbye` milestone on.

- [ ] **Step 1: Write the failing test**

```python
def test_cue_json_says_goodbye_from_the_goodbye_milestone():
    from surfaces.external_display.display import cue_payload
    example = load_layout(load_instance(REPO / "instances" / "example-workshop"))
    phases = list(example.cues)
    # mutant killed: the cue's own hint ("feedback") wins at cue 9 (reference render: "Goodbye")
    assert cue_payload([_bar(phases, "9")], example) == {"index": phases.index("9"), "hint": "goodbye"}
    assert cue_payload([_bar(phases, "8")], example)["hint"] == "feedback"
    assert cue_payload([], example) == {}
    shown = ExternalDisplay(lambda: [_bar(phases, "9")], example)
    assert shown.cue()["hint"] == "goodbye"
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k goodbye_milestone`
Expected: FAIL. `ImportError: cannot import name 'cue_payload'`.

- [ ] **Step 3: Implement** (in `display.py`, a module-level function above the class, with `ExternalDisplay.cue` delegating to it)

```python
def cue_payload(intents, layout) -> dict:
    """`{"index", "hint"}`: the cue's place in the phase bar and its hint line ("" when the
    layout maps it to none; no `hint` when the layout does not know the cue, so the page keeps
    what the tables say). From the `goodbye` milestone on the headline is the goodbye line, as
    on the previous page. `{}` without a phase bar."""
    cue = rnd.cue_state(intents, layout)
    if cue["cue_index"] is None:
        return {}
    out = {"index": cue["cue_index"]}
    if cue["goodbye"]:
        out["hint"] = "goodbye"
    elif cue["mapped"]:
        out["hint"] = cue["hint"] if isinstance(cue["hint"], str) else ""
    return out
```

```python
    def cue(self) -> dict:
        with self._lock:
            return cue_payload(self.intents(), self.layout)
```

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/display.py tests/test_external_display.py
git commit -s -m "external display: goodbye headline from the goodbye milestone (#382)"
```

---

### Task 9: A reference-shaped example room (measurements §5.4 of the design, §D)

The public goldens and the design gate draw the example instance. Its 4500 x 400 band at 100 px/m makes every sheet a fifth of the reference height (§1-2). This task gives it the reference room's structure with invented metres:
- five segments;
- strip + front = 1920 px, 1000 high;
- long walls 1050 high;
- back 1920 x 1000;
- 250 px/m.

**Files:**
- Modify: `instances/example-workshop/content/external-display/layout.json`
- Modify: `tests/test_design_gate_viewport.py:29`
- Modify: `tests/test_external_display.py:529-533` (physical front, back door)
- Test: `surfaces/external_display/tests/test_external_display_wall_metres.py` (example numbers)

`strings.json` stays unchanged. The three transition words exist, and `wallHint.arrive` stays absent because the reference shows no hint at cue 0 (measurements §D row 0).

**Interfaces:**
- Produces:
  - example `page_geometry()` walls: strip 280x1000, front 1640x1000, right 3600x1050, back 1920x1000, left 3360x1050;
  - wall viewport (10800, 1050);
  - floor viewport (3600, 2000);
  - front timer x = 280 + 1.75 × 1640 / 8.0 = 638.75 px, y = 1.05 × 1000 / 4.0 = 262.5 px.

- [ ] **Step 1: Write the failing tests**

Change `tests/test_design_gate_viewport.py:29` to `assert page_viewport("floor", layout) == (3600, 2000)`, and add:

```python
def test_example_wall_has_the_reference_room_structure():
    layout = load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))
    walls = [(w["name"], w["width"], w["height"]) for w in layout.page_geometry()["walls"]]
    # mutant killed: the 4500 x 400 band (titles and timers a fifth of the reference size)
    assert walls == [("strip", 280, 1000.0), ("front", 1640, 1000.0), ("right", 3600, 1050.0),
                     ("back", 1920, 1000.0), ("left", 3360, 1050.0)]
    assert page_viewport("wall", layout) == (10800, 1050)
```

Append to `test_external_display_wall_metres.py`:

```python
def test_example_front_timer_spans_the_front_segment():
    from shared import instance as instance_mod
    from surfaces.external_display.layout import load_layout
    repo = Path(__file__).resolve().parents[3]
    geometry = load_layout(instance_mod.load(repo / "instances" / "example-workshop")).page_geometry()
    script = (f'import {{ wallBoxes }} from "{(STATIC / "wall-metres.js").as_uri()}";'
              f"console.log(JSON.stringify(wallBoxes({json.dumps(geometry)}).timerBoxes[0]));")
    box = json.loads(subprocess.run(["node", "--input-type=module", "-e", script],
                                    capture_output=True, text=True, check=True).stdout)
    assert (box["x"], box["y"]) == pytest.approx((638.75, 262.5), abs=0.01)
```

In `tests/test_external_display.py:531-533`, change the expectations to:

```python
    assert geometry["physical"]["front"] == {"segment": "front", "first_segment": "strip",
                                             "width_m": 8.0, "height_m": 4.0, "shift_m": 1.12}
    assert geometry["physical"]["back"]["door"] == {"s0": 3.2, "s1": 4.4}
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_design_gate_viewport.py tests/test_external_display.py -k "viewport or listed_and_clean" surfaces/external_display/tests/test_external_display_wall_metres.py`
Expected: FAIL. `(1500, 840) != (3600, 2000)`, the walls list differs, the timer box is at (275, 100), and the physical front has shift 1.0.

- [ ] **Step 3: Edit `layout.json`** (keep `cues`, `milestones`, `goodbye_items` and `group_circle.seat_angles_deg` as they are; replace the rest)

```json
  "px_per_m": 250.0,
  "reference_h_px": 1050,
  "walls_px": [["strip", 280], ["front", 1640], ["right", 3600], ["back", 1920], ["left", 3360]],
  "physical_wall_segments": {"front": ["strip", "front"], "right": ["right"], "back": ["back"], "left": ["left"]},
  "walls_m": {
    "front": {"width": 8.0, "height": 4.0, "usable": [[0.0, 8.0]]},
    "right": {"width": 14.4, "height": 4.2, "usable": [[0.0, 14.4]]},
    "back": {"width": 7.68, "height": 4.0, "usable": [[0.0, 3.2], [4.4, 7.68]], "door": {"s0": 3.2, "s1": 4.4}},
    "left": {"width": 13.44, "height": 4.2, "usable": [[0.0, 13.0]], "stairs": {"s0": 0.0, "s1": 1.2}}
  },
  "groups": {"1": ["front", 5.0], "2": ["right", 4.0], "3": ["right", 9.0],
             "4": ["back", 5.5], "5": ["left", 5.0], "6": ["left", 9.5]},
  "hint_line": {"t_m": 0.6},
  "group_circle": {"radius_m": 0.5, "person_disc_radius_m": 0.17, "centre_t_m": 2.35,
                   "seat_angles_deg": [-90.0, -18.0, 54.0, 126.0, 198.0]},
  "timer": {"only_on": ["front", "back"],
            "positions": {"front": {"s": 1.75, "t": 1.05}, "back": {"s": 1.75, "t": 1.05}}},
  "floor": {"width_m": 14.4, "depth_m": 8.0, "table_positions_m": [
    {"table": 1, "x_m": 2.4, "y_m": 2.0}, {"table": 2, "x_m": 7.2, "y_m": 2.0},
    {"table": 3, "x_m": 12.0, "y_m": 2.0}, {"table": 4, "x_m": 12.0, "y_m": 6.0},
    {"table": 5, "x_m": 7.2, "y_m": 6.0}, {"table": 6, "x_m": 2.4, "y_m": 6.0}]},
```

Before saving, compare the file's current group list with `grep -n "\"groups\"" -A4 instances/example-workshop/content/external-display/layout.json`. Keep its table numbers (1–6). Only the walls and the metres change.

- [ ] **Step 4: Run every test that reads the example room**

Run: `python3 -m pytest -q tests/test_design_gate_viewport.py tests/test_design_gate_render_wiring.py tests/test_external_display.py tests/test_one_day_scenario.py surfaces/external_display/tests`
Expected: PASS.

If another test pins an example-room number, it fails here with the old value (100 px/m, 4500, 400, 1500x840). For each such failure:
- confirm the new value equals the one computed from the layout above (e.g. `round(width_m * 250)`);
- change the pin;
- list the file and line in the commit message body.

Do not change any other code to make such a test pass.

- [ ] **Step 5: Commit**

```bash
git add instances/example-workshop/content/external-display/layout.json tests/test_design_gate_viewport.py tests/test_external_display.py surfaces/external_display/tests/test_external_display_wall_metres.py
git commit -s -m "example instance: a reference-shaped room at 250 px/m (#382)"
```

---

### Task 10: Poster slots stay free (E-3)

The previous server skipped own-term slots whose spot lies in the poster box: slots 2, 7 and 15 (`original:workshop/wall.py:1689-1699`, `original:workshop/wall_layout.py:241-252`). The port takes the first free slot (`render.py:573-578`).

**Files:**
- Modify: `surfaces/external_display/render.py:573-578`
- Test: `tests/test_external_display.py`

- [ ] **Step 1: Write the failing test**

```python
def test_slots_in_the_poster_box_stay_free():
    from surfaces.external_display import layout as lay
    skipped = [i for i in range(lay.GROUP_TERM_CAP) if lay.in_poster_box(*lay.slot_offset(i))]
    assert skipped == [2, 7, 15]
    wall = WallState(default_layout())
    terms = [{"term": f"word{k}", "persons": [], "mentions": 1} for k in range(14)]
    state = wall.update([_intent("terms:01", "artefact", {"terms": terms})], now_ms=1)
    slots = sorted(t["slot"]["i"] for t in state["terms"] if t["slot"])
    # mutant killed: the first free slot taken (a term drawn on top of the poster)
    assert not set(slots) & {2, 7, 15}
    assert slots == [i for i in range(lay.GROUP_TERM_CAP) if i not in (2, 7, 15)][:13]
    assert sum(1 for t in state["terms"] if t["slot"] is None) == 1    # 13 slots, 14 terms
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k poster_box`
Expected: FAIL. `assert not {2, 7} & {2, 7, 15}` (slots 0..13 taken).

- [ ] **Step 3: Implement**

```python
    def _free_slot_index(self, nn: str) -> Optional[int]:
        """The first free own-term slot, skipping those whose spot lies in the poster box
        (the poster takes that place once the table has one)."""
        slots = self._table_slots.setdefault(nn, {})
        for i in range(lay.GROUP_TERM_CAP):
            if i not in slots and not lay.in_poster_box(*lay.slot_offset(i)):
                return i
        return None
```

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py`
Expected: the new test passes. `test_wall_state_from_intents_matches_golden` may now fail for `wall_state_interview` if its input has 3 or more terms at a table. That golden is updated in Task 15, so do not commit a red suite: run Step 5 of Task 15 for that one golden now. Recompute `wall_state_interview.expected.json` as described there, check the change is only `slot.i` and `pos` of the third term on, and commit it with this task.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/render.py tests/test_external_display.py tests/golden/external_display/
git commit -s -m "external display: own-term slots in the poster box stay free, as before (#382)"
```

---

### Task 11: The previous theme layout (E-1)

The previous server placed theme anchors on an ellipse and fanned members below them (`original:workshop/wall_theme_layout.py:79-130`, applied at `original:workshop/wall.py:2432-2469`). The port puts the anchor at the members' mean and leaves the terms where they were (`render.py:762-800`).

**Files:**
- Create: `surfaces/external_display/theme_layout.py` (pure port)
- Modify: `surfaces/external_display/render.py:762-800` (`_group_themes`), plus the call order in `update` (see Step 4)
- Modify: `surfaces/external_display/PROVENANCE.toml` (new row; render.py sha256)
- Test: `tests/test_external_display_theme_layout.py` (new)

**Interfaces:**
- Produces:
  - `layout_scope(themes: list[dict], contrasts: list[dict], member_order: dict[str, list[str]], *, half_u: float, half_v: float, ref_w: float, ref_h: float, scale: float = 1.0) -> GroupLayout`;
  - `GroupLayout(anchors: dict[str, tuple[float, float]], terms: dict[str, tuple[float, float]])`, with offsets (du, dv) from the group's point.

- [ ] **Step 1: Write the failing tests** (`tests/test_external_display_theme_layout.py`)

```python
"""The previous theme layout, ported (measurements E-1). The golden numbers were computed by
running the previous implementation's `layout_scope` on the same input."""
from __future__ import annotations

import pytest

from shared.surface import ViewIntent
from surfaces.external_display import layout as lay
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState
from surfaces.external_display.theme_layout import layout_scope

THEMES = [{"id": "a", "name": "A", "term_ids": ["w1", "w2", "w3"]},
          {"id": "b", "name": "B", "term_ids": ["w4", "w5"]}]


def test_layout_scope_matches_the_previous_implementation():
    got = layout_scope(THEMES, [{"a": "w3", "b": "w5"}], {t["id"]: t["term_ids"] for t in THEMES},
                       half_u=0.02, half_v=0.2, ref_w=11049, ref_h=1050)
    assert got.anchors["a"] == pytest.approx((0.0, -0.11), abs=1e-6)
    assert got.anchors["b"] == pytest.approx((0.0, 0.11), abs=1e-6)
    want = {"w1": (0.0, -0.06619), "w2": (0.003521, -0.060861), "w3": (0.0, -0.06619),
            "w4": (0.0, 0.15381), "w5": (0.0, 0.264286)}
    for wid, pos in want.items():
        assert got.terms[wid] == pytest.approx(pos, abs=1e-6), wid


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def test_wall_state_places_anchors_and_members_by_the_theme_layout():
    layout = default_layout()
    wall = WallState(layout)
    words = ["lantern", "river", "bridge", "garden"]
    intents = [_vi("terms:01", "artefact", {"terms": [{"term": w, "persons": [], "mentions": 1} for w in words]}),
               _vi("themes:01", "graph", {"themes": [
                   {"id": "t1", "name": "Light", "term_ids": ["lantern", "river"]},
                   {"id": "t2", "name": "Ways", "term_ids": ["bridge", "garden"]}], "contrasts": []})]
    state = wall.update(intents, now_ms=1)
    group = state["groups"][0]
    gu = group["pos"]["u"]
    wid = {t["label"]: t["id"] for t in state["terms"]}          # ids by words, order-free
    order = {"t1": [wid["lantern"], wid["river"]], "t2": [wid["bridge"], wid["garden"]]}
    expected = layout_scope(
        [{"id": "t1", "term_ids": order["t1"]}, {"id": "t2", "term_ids": order["t2"]}], [], order,
        half_u=lay.cloud_half_u(), half_v=lay.CLOUD_HALF_V,
        ref_w=layout.reference_w_px, ref_h=layout.reference_h_px)
    t1 = group["themes"][0]
    du, dv = expected.anchors["t1"]
    # mutant killed: the anchor at the members' mean position
    assert (t1["pos"]["u"], t1["pos"]["v"]) == pytest.approx(((gu + du) % 1.0, lay.GROUP_V + dv), abs=1e-6)
    lantern = next(t for t in state["terms"] if t["label"] == "lantern")
    du, dv = expected.terms[wid["lantern"]]
    # mutant killed: themed terms left on their slot spiral
    assert (lantern["pos"]["u"], lantern["pos"]["v"]) == pytest.approx(
        ((gu + du) % 1.0, lay.GROUP_V + dv), abs=1e-6)
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display_theme_layout.py`
Expected: FAIL. `ModuleNotFoundError: No module named 'surfaces.external_display.theme_layout'`.

- [ ] **Step 3: Create `surfaces/external_display/theme_layout.py`**

This is a line-for-line port of `original:workshop/wall_theme_layout.py:14-50`, `:79-130`, with `REF_W`/`REF_H` as parameters: the panorama of the room in use, which equals 11049 x 1050 in the reference room.

```python
# CoThinker — surfaces/external_display: the theme layout of a group's cloud
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Theme anchors on an ellipse inside the group's cloud and each theme's members on a
golden-angle fan below its heading; a contrast pair is pulled apart as the widest pair.
Offsets are (du, dv) fractions of the panorama. Pure; ported from the previous wall."""
from __future__ import annotations

import math
from dataclasses import dataclass

ANCHOR_FRACTION = 0.55                # anchors on this fraction of the cloud's half-axes
MEMBER_R0_PX, MEMBER_DR_PX = 18.0, 14.0
MEMBER_TOP_GAP_PX = 28.0              # members start this far below the heading's anchor
MEMBER_FAN_X = 1.8                    # the fan is wider than tall (labels are wide)
CONTRAST_MIN_SPAN_PX = 180.0
CONTRAST_SPAN_FACTOR = 2.4
GOLDEN_ANGLE_DEG = 137.508


@dataclass(frozen=True)
class GroupLayout:
    anchors: dict          # theme id -> (du, dv)
    terms: dict            # term id -> (du, dv)


def _spiral_r(j: int) -> float:
    return MEMBER_R0_PX + MEMBER_DR_PX * math.sqrt(j)


def _spiral_px(j: int) -> tuple:
    """Member j's offset from its anchor in px: a half spiral below the anchor."""
    r = _spiral_r(j)
    a = (math.pi / 2 + math.radians(j * GOLDEN_ANGLE_DEG)) % math.pi
    return (MEMBER_FAN_X * r * math.cos(a), MEMBER_TOP_GAP_PX + r * math.sin(a))


def layout_scope(themes: list, contrasts: list, member_order: dict, *, half_u: float,
                 half_v: float, ref_w: float, ref_h: float, scale: float = 1.0) -> GroupLayout:
    n = len(themes)
    anchors: dict = {}
    for k, theme in enumerate(themes):
        th = math.radians(-90.0 + 360.0 * k / n)
        anchors[theme["id"]] = (ANCHOR_FRACTION * half_u * math.cos(th),
                                ANCHOR_FRACTION * half_v * math.sin(th))
    side_theme: dict = {}
    for c in contrasts:
        for w in (c["a"], c["b"]):
            for theme in themes:
                if w in member_order.get(theme["id"], theme.get("term_ids", [])):
                    side_theme.setdefault(w, theme["id"])
    terms: dict = {}
    r_max: dict = {}
    for theme in themes:
        tid = theme["id"]
        rest = [w for w in member_order.get(tid, theme.get("term_ids", [])) if w not in side_theme]
        ax, ay = anchors[tid]
        for j, w in enumerate(rest):
            dx, dy = _spiral_px(j)
            terms[w] = (ax + dx / ref_w * scale, ay + dy / ref_h * scale)
        r_max[tid] = max((_spiral_r(j) for j in range(len(rest))), default=MEMBER_R0_PX)
    px = lambda du, dv: (du * ref_w, dv * ref_h)  # noqa: E731
    low = (MEMBER_TOP_GAP_PX + MEMBER_R0_PX) * scale
    for c in contrasts:
        ta, tb = side_theme.get(c["a"]), side_theme.get(c["b"])
        if ta is None or tb is None:
            continue
        span = max(CONTRAST_SPAN_FACTOR * MEMBER_FAN_X * max(r_max[ta], r_max[tb]),
                   CONTRAST_MIN_SPAN_PX * MEMBER_FAN_X) * scale
        if ta == tb:
            ax, ay = px(*anchors[ta])
            ay += low
            pa, pb = (ax - span / 2, ay), (ax + span / 2, ay)
        else:
            a1, a2 = px(*anchors[ta]), px(*anchors[tb])
            d = math.dist(a1, a2)
            ux, uy = ((a1[0] - a2[0]) / d, (a1[1] - a2[1]) / d) if d else (-1.0, 0.0)
            pa = (a1[0] + ux * span / 2, a1[1] + uy * span / 2)
            pb = (a2[0] - ux * span / 2, a2[1] - uy * span / 2)
            pa = (pa[0], max(pa[1], a1[1] + low))
            pb = (pb[0], max(pb[1], a2[1] + low))
        terms[c["a"]] = (pa[0] / ref_w, pa[1] / ref_h)
        terms[c["b"]] = (pb[0] / ref_w, pb[1] / ref_h)
    return GroupLayout(anchors=anchors, terms=terms)
```

- [ ] **Step 4: Apply it in `render.py`**

Add `from . import theme_layout` next to the existing `layout as lay` import.

In `_group_themes`, collect for each kept theme:
- `ids`, the shown members (unchanged);
- `order`, every member that has a wall id, shown or queued, in the round's order:

```python
            order: list[str] = []
            for hub in th.get("term_ids") if isinstance(th.get("term_ids"), list) else []:
                tid = self._wall_id(nn, hub)
                if tid is not None and tid not in order:
                    order.append(tid)
```

Keep `themes.append({"id", "name", "term_ids": ids})` without `pos` for now, plus a parallel `orders[th["id"]] = order`. After the theme and contrast loops, and before the signature:

```python
        if themes:
            placed = theme_layout.layout_scope(
                themes, contrasts, orders, half_u=lay.cloud_half_u(), half_v=lay.CLOUD_HALF_V,
                ref_w=self.layout.reference_w_px, ref_h=self.layout.reference_h_px)
            gu = (self._angles.get(nn, 0.0) % 360.0) / 360.0
            for tid, (du, dv) in placed.terms.items():
                if tid in shown:
                    self.terms[tid].pos = {"u": round((gu + du) % 1.0, 6), "v": round(lay.GROUP_V + dv, 6)}
            for th in themes:
                du, dv = placed.anchors[th["id"]]
                th["pos"] = {"u": round((gu + du) % 1.0, 6), "v": round(lay.GROUP_V + dv, 6)}
```

`_group_themes` needs the group's angle. In `update`, set `self._angles = angles` before `_build_groups` (line 978). In `reset()`, add `self._angles: dict = {}`. Delete the now-unused `_circular_mean_u` only if `grep -n "_circular_mean_u" surfaces/external_display/render.py` shows no other caller.

`_terms_output()` runs after `_build_groups` (`render.py:998`), so the moved positions reach `state["terms"]`.

Update the docstring of `_group_themes`: "…its anchor and its members are placed by the previous theme layout (theme_layout.py)".

- [ ] **Step 5: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display_theme_layout.py tests/test_external_display.py tests/test_one_day_scenario.py`
Expected: PASS. The three existing wall goldens carry no themes, so they stay unchanged.

- [ ] **Step 6: PROVENANCE.** Add a row:

```toml
[[file]]
path = "surfaces/external_display/theme_layout.py"
sha256 = "<sha256 of the file>"
reviewed = true
note = "ported; the panorama size is a parameter instead of the previous fixed reference size; tuning comments with internal references dropped"
```

Update the `render.py` sha256 and append "; group themes placed by the previous theme layout, poster slots skipped (#382)" to its note.

- [ ] **Step 7: Commit**

```bash
git add surfaces/external_display/theme_layout.py surfaces/external_display/render.py surfaces/external_display/PROVENANCE.toml tests/test_external_display_theme_layout.py
git commit -s -m "external display: theme anchors and members placed by the previous theme layout (#382)"
```

---

### Task 12: A poster title naming a person placeholder is dropped (E-4, title half)

`original:workshop/wall.py:1175-1178` (and the final scrub at `:624-665`) drops a poster title that matches `\bP\d+`. The possessive "P3s" must match too, so the pattern has no trailing `\b`.

**Files:**
- Modify: `surfaces/external_display/render.py:100-112` (`poster_view`)
- Test: `tests/test_external_display.py`

- [ ] **Step 1: Write the failing test**

```python
def test_a_poster_title_with_a_person_placeholder_is_dropped():
    from surfaces.external_display.render import poster_view
    offer = {"artefact": "a.png", "version": 2, "w": 3, "h": 4}
    # mutant killed: the title shown as given (a seat placeholder on the wall)
    assert poster_view("01", {**offer, "title": "P3s workshop"})["title"] == ""
    assert poster_view("01", {**offer, "title": "With P2 at the river"})["title"] == ""
    assert poster_view("01", {**offer, "title": "Pier 4"})["title"] == "Pier 4"
    assert poster_view("01", {**offer, "title": "MP3 player"})["title"] == "MP3 player"
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k person_placeholder`
Expected: FAIL. `assert 'P3s workshop' == ''`.

- [ ] **Step 3: Implement.** Add near `POSTER_PREFIX`:

```python
# A seat placeholder (P1 … P5, also "P3s") never reaches the wall as text.
PLACEHOLDER_RE = re.compile(r"\bP\d+")
```

In `poster_view`, replace the `title = …` line with:

```python
    title = p.get("title") if isinstance(p.get("title"), str) else ""
    if PLACEHOLDER_RE.search(title):
        title = ""
```

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/render.py tests/test_external_display.py
git commit -s -m "external display: poster titles naming a seat placeholder are dropped (#382)"
```

---

### Task 13: The lit speaker and the 1b timer start (E-6, E-7)

**E-6.** The previous wall lit the speaking person (`original:workshop/wall.py:668-686`, `:2524`). The port reads `table:<nn>.speaking` (`render.py:910-912`), but `room_source.py` never sets it.

The table's interview block publishes a `turn` intent (`blocks/interview_round/__init__.py:75`, payload from `blocks/interview_round/turns.py:251-267`): `person` is the seat placeholder `P<n>`, and a turn is running while `state` is in `TURN_ACTIVE_STATES` (`turns.py:40`).

ANNAHME: the introduction round at cue 1b publishes the same `turn` intent. Step 6 verifies it.

**E-7.** At cue 1b the previous timer counted the 6 minutes from the Go into 1b. The port keeps `phase_key = "role_finding"` because `room_source.py:93` writes `introduce: False`, so t0 stays at the start of cue 1. The cue table already names the timer key of every timed cue (`master_timer`). A cue's key that ranks above the tables' key raises it, one-way, as the rank order already does (`render.py:73-74`).

**Files:**
- Modify: `surfaces/external_display/room_source.py:83-94` (`table_state`), `:97-136` (`room_intents`), docstring `:20-21`
- Modify: `surfaces/external_display/render.py:990-996`
- Test: `tests/test_one_day_forward.py`, `tests/test_external_display.py`

**Interfaces:**
- Produces:
  - `room_source.table_speaker(board: list[ViewIntent]) -> str | None`;
  - `table_state(..., speaking: str | None = None)` carries `"speaking"` when given.

- [ ] **Step 1: Write the failing tests**

`tests/test_one_day_forward.py`:

```python
def test_the_running_turn_lights_its_speaker():
    turn = _vi("turn", payload={"state": "answering", "person": "P2"})
    room = _Room({"01": _Table([turn])})
    table = next(i for i in room_source.room_intents(room) if i.id == "table:01")
    # mutant killed: no `speaking` (no lit person on the wall)
    assert table.payload["speaking"] == "P2"
    idle = _Room({"01": _Table([_vi("turn", payload={"state": "ready", "person": "P2"})])})
    table = next(i for i in room_source.room_intents(idle) if i.id == "table:01")
    assert "speaking" not in table.payload
    assert room_source.table_speaker([_vi("turn", audience="person:P2",
                                          payload={"state": "answering", "person": "P2"})]) is None
```

`tests/test_external_display.py`:

```python
def test_the_1b_timer_starts_at_the_go_into_1b():
    case = _input("wall_state_interview")
    layout = Layout.from_dict(json.loads(
        (REPO / "instances/example-workshop/content/external-display/layout.json").read_text("utf-8")))
    phases = list(layout.cues)
    tables = {nn: dict(t, role_finding={"active": True, "introduce": False}, sort=False,
                       prologue=False, released=False) for nn, t in case["tables"].items()}
    wall = WallState(layout)
    one = dict(case, tables=tables, cue_index=phases.index("1"))
    wall.update(_wall_intents(one, phases), now_ms=1000)
    oneb = dict(one, cue_index=phases.index("1b"))
    state = wall.update(_wall_intents(oneb, phases), now_ms=181000)
    # mutant killed: t0 kept at cue 1 (the 6 min count about 3 min low)
    assert state["phase_key"] == "introduce"
    assert state["phase_started_at_ms"] == 181000
    three = dict(one, cue_index=phases.index("3"))
    later = wall.update(_wall_intents(three, phases), now_ms=500000)
    assert (later["phase_key"], later["phase_started_at_ms"]) == ("interview", 500000)
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_one_day_forward.py tests/test_external_display.py -k "speaker or 1b_timer"`
Expected: FAIL. `KeyError: 'speaking'` and `assert 'role_finding' == 'introduce'`.

- [ ] **Step 3: Implement `room_source.py`**

```python
from blocks.interview_round.turns import TURN_ACTIVE_STATES


def table_speaker(board: list[ViewIntent]) -> str | None:
    """The seat placeholder whose turn runs at this table (the interview block's `turn`
    intent), None between turns."""
    for intent in board:
        p = intent.payload if isinstance(intent.payload, dict) else {}
        if intent.id == "turn" and intent.audience == "room" \
                and p.get("state") in TURN_ACTIVE_STATES and isinstance(p.get("person"), str):
            return p["person"]
    return None
```

In `table_state`, add the parameter `speaking: str | None = None` and `if speaking: state["speaking"] = speaking`.

In `room_intents`, move the board read (lines 124–130) above the two `intents.append(...)` calls at lines 121–123. Then pass `speaking=table_speaker(board)` to `table_state`. The order of the emitted intents is unchanged: seats, table, forwarded, terms.

Update the docstring lines 20–21: "Not produced, because the room does not expose it: the explicit `released` flag (the feedback step stands for it). The speaking seat comes from the table's own `turn` intent."

- [ ] **Step 4: Implement `render.py`** (after `phase_key = room_phase_key(...)`, before `if feedback_mode:`)

```python
        cue_key = cue["master_timer_phase_key"]
        if isinstance(cue_key, str) and PHASE_KEY_RANK.get(cue_key, -1) > PHASE_KEY_RANK.get(phase_key, -1):
            phase_key = cue_key      # the cue table's timer key moves the timer on (one-way)
```

- [ ] **Step 5: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_one_day_forward.py tests/test_external_display.py tests/test_one_day_scenario.py tests/test_inscribe_production_dashboard.py`
Expected: PASS.

- [ ] **Step 6: Verify the ANNAHME for 1b.** Run `grep -n "def intro_done\|def _intro\|intro" blocks/interview_round/turns.py blocks/interview_round/flow.py`. Then read whether the introduction round sets `turn_state` to an active state with `turn_person`.
  - If it does, note "1b speaker: from the same `turn` intent" in the commit body.
  - If it does not, add a line to the gate list at the top of this plan: "G13 (E-6 at 1b): the introduction round publishes no speaking seat. **Deliberate, needs the maintainer's yes**". Do not add a second source.

- [ ] **Step 7: Commit**

```bash
git add surfaces/external_display/room_source.py surfaces/external_display/render.py tests/test_one_day_forward.py tests/test_external_display.py
git commit -s -m "external display: lit speaker from the table's turn, 1b timer from the cue table (#382)"
```

---

### Task 14: Feedback wall: folded across tables, headings from three terms, gaps for every group (E-8, the part the intents allow)

The previous feedback wall (`original:workshop/wall.py:2298-2343`, `:174-176`, `:2283-2290`, `:2387`) did five things:
- folded one keyword across tables into one node, with weight = the tables naming it;
- cut labels at 80 characters;
- dropped placeholders;
- drew no heading below 3 terms;
- left a poster gap for every group.

The port keeps one node per (table, keyword), links the same word across tables, and leaves gaps only for groups with a poster. Similarity links and the room-wide theme round stay on the gate list (G8), so after folding the link list is empty.

**Files:**
- Modify: `surfaces/external_display/render.py:802-874` (`_feedback_wall`)
- Test: `tests/test_external_display.py`

- [ ] **Step 1: Write the failing test**

```python
def test_feedback_wall_folds_keywords_across_tables():
    layout = default_layout()
    wall = WallState(layout)
    long_word = "x" * 90
    intents = [_bar(PHASES, "8"),
               _intent("table:01", "status", {"feedback": True}),
               _intent("table:02", "status", {"feedback": True}),
               _intent("feedback:01", "status", {"keywords": ["Trust", "time", "P2 said", long_word]}),
               _intent("feedback:02", "status", {"keywords": ["trust", "space"]}),
               _intent("poster:01", "artefact", {"artefact": "a.png", "w": 3, "h": 4})]
    fw = wall.update(intents, now_ms=1)["feedback_wall"]
    labels = sorted(t["label"] for t in fw["terms"])
    # mutants killed: one node per table and keyword; placeholder kept; label not cut
    assert labels == sorted(["Trust", "time", "space", "x" * 80])
    trust = next(t for t in fw["terms"] if t["label"] == "Trust")
    assert trust["weight"] == 2
    assert fw["links"] == []
```

```python
def test_feedback_themes_need_three_terms_and_every_group_leaves_a_gap(monkeypatch):
    from surfaces.external_display import layout as lay
    seen = {}

    class _Spy(lay.FeedbackLayout):
        def layout(self, terms, themes, group_us, prev=None):
            seen["themes"], seen["group_us"] = themes, group_us
            return {"terms": {}, "themes": {}}
    monkeypatch.setattr(lay, "FeedbackLayout", _Spy)
    wall = WallState(default_layout())
    words = [{"term": w, "persons": [], "mentions": 1} for w in ("alder", "birch")]
    before = [_intent("terms:01", "artefact", {"terms": words}),
              _intent("table:02", "status", {}),
              _intent("themes:01", "graph", {"themes": [
                  {"id": "t1", "name": "Trees", "term_ids": ["alder", "birch"]}]})]
    wall.update(before, now_ms=1)                     # the table's theme round: two terms
    feedback = [_intent("terms:01", "artefact", {"terms": words}),
                _intent("table:01", "status", {"feedback": True}),
                _intent("table:02", "status", {"feedback": True}),
                _intent("feedback:01", "status", {"keywords": ["alder", "birch"]})]
    wall.update(feedback, now_ms=2)
    # mutant killed: gaps only for groups with a poster (none here)
    assert len(seen["group_us"]) == 2
    # mutant killed: a heading over two terms (the previous wall needed three)
    assert seen["themes"] == []
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k feedback_wall_folds`
Expected: FAIL. The labels list holds `Trust` and `trust` as two nodes and includes `P2 said`.

Run: `python3 -m pytest -q tests/test_external_display.py -k three_terms`
Expected: FAIL. `assert 0 == 2` (no poster, no gap).

- [ ] **Step 3: Implement.** Replace the body of `_feedback_wall` up to `posters = …` with:

```python
        labels: dict[str, str] = {}
        tables_of: dict[str, set] = {}
        for nn in tables:
            words = _dict(feedback_in.get(nn)).get("keywords")
            for word in words if isinstance(words, list) else []:
                if not isinstance(word, str) or PLACEHOLDER_RE.search(word):
                    continue
                slug = keyword_slug(word)
                if not slug:
                    continue
                labels.setdefault(slug, word.strip()[:FEEDBACK_LABEL_MAX])
                tables_of.setdefault(slug, set()).add(nn)
        terms = [{"id": f"f_{slug}", "label": labels[slug], "weight": len(tables_of[slug]),
                  "tables": sorted(tables_of[slug])} for slug in labels]
        links: list[dict] = []      # similarity links need data the intents do not carry (gate G8)
        placed: set = set()
        themes: list[dict] = []
        for nn in tables:
            for th in self._group_themes_now.get(nn, []):
                slugs = {keyword_slug(self.terms[t].label) for t in th["term_ids"] if t in self.terms}
                ids = [t["id"] for t in terms if keyword_slug(t["label"]) in slugs and t["id"] not in placed]
                if len(ids) >= FEEDBACK_THEME_MIN_TERMS:
                    placed.update(ids)
                    themes.append({"id": f"fb-{th['id']}", "name": th["name"], "term_ids": ids})
        posters = [dict(view, table=nn) for nn in tables if nn in posters_in
                   for view in [poster_view(nn, posters_in[nn])] if view is not None]
        group_us = [(angles.get(nn, 0.0) % 360.0) / 360.0 for nn in tables]
```

Add these constants near `FEEDBACK_SLUG_RE`:

```python
FEEDBACK_LABEL_MAX = 80          # a feedback term's label is cut here, as before
FEEDBACK_THEME_MIN_TERMS = 3     # no heading for fewer terms, as before
```

`PLACEHOLDER_RE` comes from Task 12. Keep the rest of the function (signature, layout call, `at()`, return) unchanged. A term's `table` key becomes `tables` (a list). Check the page with `grep -n "\.table\b" surfaces/external_display/static/wall.js | grep -i feedback`. If `wall.js` reads `term.table` for feedback terms, keep `"table": sorted(tables_of[slug])[0]` as well. Do not change `wall.js`.

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py tests/test_one_day_scenario.py`
Expected: PASS. If `wall_state_feedback` changes, the change is limited to `feedback_wall.terms` ids, `links` and `version`. Update that golden as in Task 15 Step 3 and commit it with this task.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/render.py tests/test_external_display.py tests/golden/external_display/
git commit -s -m "external display: feedback wall folds keywords across tables, as before (#382)"
```

---

### Task 15: Goldens

**Files:**
- Modify: `tests/golden/external_display/layout_geometry.input.json` (cue table)
- Modify: `tests/golden/external_display/cue_and_room_mode.expected.json`
- Create: `tests/golden/external_display/wall_state_goodbye.input.json`, `wall_state_goodbye.expected.json`
- Modify: `tests/test_external_display.py:72-78` (`_wall_intents` reads `extra_intents`), `:89-97`, `:146-168`

- [ ] **Step 1: Write the failing assertions**

In `test_cue_and_room_mode_from_phase_bar`, add inside the per-row loop:

```python
        assert room_mode(intents, layout).get("grid_fade", False) is row["grid_fade"]
```

In `test_wall_state_from_intents_matches_golden`, extend the name tuple with `"wall_state_goodbye"`. In `_wall_intents`, append:

```python
    out += [_intent(e["id"], e["kind"], e["payload"]) for e in case.get("extra_intents", [])]
```

- [ ] **Step 2: Fix the cue-table input to the previous cue table** (measurements §E)

In `layout_geometry.input.json` → `layout.cues`:
- `"1b".master_timer`: `"vorstellen"` → `"introduce"`;
- move `room_mode` `{"label_key": "room.return"}` from `"6"` to `"7"`.

In `cue_and_room_mode.expected.json` → `per_cue`:
- the row with `"phase": "1b"` gets `"master_timer_phase_key": "introduce"`;
- `"6"` gets `"room_mode_label": null`;
- `"7"` gets `"room_mode_label": "room.return"`;
- every row gets `"grid_fade"`: `true` for `"phase": "2"`, `false` otherwise.

Run: `python3 -m pytest -q tests/test_external_display.py -k "cue_and_room_mode or golden"`
Expected before Step 3: FAIL with `FileNotFoundError: ... wall_state_goodbye.input.json`. The cue test passes.

- [ ] **Step 3: Create the goodbye golden.**

`wall_state_goodbye.input.json`:
- copy `wall_state_feedback.input.json`;
- set `"cue_index": 11` (cue 9);
- add `"extra_intents"`: a `themes:01` graph intent with two themes over the table's terms, a `poster:01` artefact `{"artefact": "a.png", "version": 2, "w": 3, "h": 4, "title": "Lanterns by the river"}`, and a `feedback:01` status `{"keywords": ["light", "river", "bridge"]}`.

Then write the expected file from the code:

```bash
python3 -c "import json,sys;sys.path.insert(0,'.');import tests.test_external_display as t;c=t._input('wall_state_goodbye');s=t._wire(t._wall(c).update(t._wall_intents(c,t.PHASES),now_ms=c['now_ms']));s.pop('schema');s.pop('room_mode');s.pop('cue_milestones',None);print(json.dumps(s,indent=1,sort_keys=True))" > tests/golden/external_display/wall_state_goodbye.expected.json
```

Before committing, check three values by hand against independent numbers:
1. `goodbye` is `true`;
2. `feedback_wall.posters[0].title == "Lanterns by the river"` and `src == "/wall/poster/01?v=2"`;
3. `feedback_wall.terms` has one node per keyword with `id` `f_<keyword>`.

If any differs, the code is wrong, not the golden. Go back to the task that owns it (8, 12 or 14).

For `wall_state_interview.expected.json` changed by Task 10 (if not already committed there), regenerate it the same way and check that only `slot.i`/`pos` of terms from the third on changed.

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/golden/external_display/ tests/test_external_display.py
git commit -s -m "goldens: previous cue table, grid fade, a goodbye-cue wall with theme and poster (#382)"
```

---

### Task 16: PROVENANCE: every row current, not only the static files

`tests/test_external_display.py::test_static_files_listed_and_clean` checks sha256 for `static/` only. Today the `layout.py` and `render.py` rows were already stale before this plan (checked 2026-12-09).

**Files:**
- Modify: `surfaces/external_display/PROVENANCE.toml`
- Test: `tests/test_external_display.py`

- [ ] **Step 1: Write the failing test**

```python
def test_every_provenance_row_matches_its_file():
    provenance = tomllib.loads((SURFACE / "PROVENANCE.toml").read_text(encoding="utf-8"))
    for row in provenance["file"]:
        path = REPO / row["path"]
        # mutant killed: a ported file changed without its provenance row
        assert path.is_file(), row["path"]
        assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest(), row["path"]
        assert row["reviewed"] is True and row["note"].strip(), row["path"]
```

- [ ] **Step 2: Run and confirm failure**

Run: `python3 -m pytest -q tests/test_external_display.py -k every_provenance_row`
Expected: FAIL on `surfaces/external_display/layout.py` or `render.py` (sha mismatch), unless Tasks 6 and 11 already refreshed them. In that case it passes; record that in the commit body.

- [ ] **Step 3: Refresh.** For every row, compute `python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" <path>` and write the value. Notes for files changed in this plan must say what moved back to the previous behaviour. `theme_layout.py` is listed (Task 11).

- [ ] **Step 4: Run and confirm pass**

Run: `python3 -m pytest -q tests/test_external_display.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/external_display/PROVENANCE.toml tests/test_external_display.py
git commit -s -m "external display: every provenance row pinned to its file (#382)"
```

---

### Task 17: Local acceptance run against the reference instance (never committed)

This produces the issue's acceptance evidence: one old|new sheet per cue and wall segment, plus the floor per cue. Everything in this task lives outside the repository and is not committed.

**Inputs (local, private):**
- the reference run directory (`manifest.json`, `behaviour.jsonl`, `wall/`, `floor/`, `room/` PNGs);
- a private instance directory with `content/external-display/layout.json`, `strings.json` and icons.

- [ ] **Step 1: Write the private instance's `layout.json`** from the numbers in measurements §E, last paragraph:
- `px_per_m` 233.3, `reference_h_px` 1050;
- `walls_px` `[["strip",284,1000],["front",1635,1000],["right",3710,1050],["back",1920,1000],["left",3500,1050]]` (explicit heights, Task 6);
- `walls_m` front 8.23 x 4.29, right 15.90 x 4.50, back 8.23 x 4.29 (door 3.515–4.715), left 15.00 x 4.50 (stairs 0–1.35, usable to 14.55);
- eight groups (1 front 6.0, 2 right 5.47, 3 right 9.77, 4 right 14.07, 5 back 6.4725, 6 left 3.766, 7 left 7.573, 8 left 11.379);
- hint 0.60;
- group circle radius 0.50, disc 0.17, centre 2.35, seat angles −90, −18, 54, 126, 198;
- timers front s 1.75 t 1.05, back s 1.7575 t 1.05;
- floor 15.90 x 8.64 with the eight spots of measurements §C;
- the previous cue table (measurements §E): cues 0, 0b, 1, 1b, 2, 3, 4, 5, 6, 7, 8, 9, in this order, with milestones `login` 0b, `qr_strict` 1, `grid_hidden` 2, `feedback_ring` 7, `feedback` 8, `goodbye` 9.

`strings.json` holds the reference words for the three transitions under the reference's label keys.

- [ ] **Step 2: Check the layout loads**

Run: `python3 -c "from shared import instance as i;from surfaces.external_display.layout import load_layout;g=load_layout(i.load(__import__('sys').argv[1])).page_geometry();print([(w['name'],w['width'],w['height']) for w in g['walls']])" <private-instance-dir>`
Expected: `[('strip', 284, 1000), ('front', 1635, 1000), ('right', 3710, 1050), ('back', 1920, 1000), ('left', 3500, 1050)]`

- [ ] **Step 3: Replay every checkpoint and compose the sheets**

Run (timeout 900000 ms, foreground): `python3 -m tools.design_gate.render_external_display <local-out-dir> --instance <private-instance-dir> --replay <reference-run>/behaviour.jsonl --old <reference-run>`
Expected: `wrote <n> sheets, <m> without partner` and exit code 0. A non-zero exit lists, in `<local-out-dir>/sheets/pairs.json`, every old wall or floor render without a partner. Fix the cause (usually a variant name) and rerun.

- [ ] **Step 4: Check every sheet against the element inventory** (measurements §D), checkpoint by checkpoint:
- wall: persons, lit person, timers F+B and their x (front ≈ 631.7, back ≈ 6039.0), hint line, transition overlay with word and sentence at full window size, terms, theme headings, posters, goodbye plates, grid on or off;
- floor: rings, markers, QR at 0b-open, login lines, chair marks, big circle.

Write one line per checkpoint into a local `acceptance.md`: "same", or the difference with its gate-list id. A difference that is neither on the gate list nor explained by the token look (G5) is a bug. File it under #382 as a comment; do not fix it outside a test-first task.

Also verify the chair-mark ANNAHME (measurements §C, last bullet) on the floor sheets at cues 5 and 6.

- [ ] **Step 5: Attach the sheets to issue #382.** Upload `<local-out-dir>/sheets/*.png`, `pairs.json` and `acceptance.md` as attachments to a comment on #382. Do not add them to the repository. Run `git status --short`. Expected: no file under the local output paths.

---

### Task 18: Final checks

- [ ] **Step 1: Full suite.** cc-run runs `python3 -m pytest -q` at the root once after the run. When working outside cc-run, run it yourself.
Expected: all passed, skips only for the optional backends.

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py`
Expected: exit code 0, no finding.

- [ ] **Step 3: Hygiene grep** over this issue's documents

Run: `grep -rnEi 't_[0-9a-f]{8}|fac[t]ory|arc[h]ive|kan[b]an|/m[n]t/|/ho[m]e/|so[f]ia|\.cc-con[t]ext' docs/superpowers/specs/2026-12-09-external-display-1to1-*.md docs/superpowers/plans/2026-12-09-external-display-1to1.md`
Expected: no output (exit code 1). The bracketed letters match the same words as the issue's pattern, without matching this line itself.

- [ ] **Step 4: Ask for review.** Open the pull request as a draft with `Closes #382`. Its body lists the gate list (G1–G12, plus G13 if Task 13 Step 6 added it) for the maintainer's decision, and links the acceptance comment of Task 17.
