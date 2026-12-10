# CoThinker — surfaces/external_display: room geometry and layout
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Where things stand on the walls, from instance content.

A room is described by `external-display/layout.json` in the instance content: the
wall segments in panorama order, the real walls with their usable ranges and
exclusion zones (a door, a staircase), the fixed wall position of every group, the
chair circle, the master timer, and the cue table that ties phase ids to what the
wall shows. Without that file `default_layout()` stands in: four equal walls with
two groups each.

Pure geometry, no I/O and no clock, except `load_layout`, which reads the one file.
The numbers of the previous wall implementation moved into instance content; the
formulas are unchanged and pinned by golden files (tests/golden/external_display).

Three parts, in this order: the room geometry (`Layout`) with the placement math for
group clouds, the Room Look field table (live-tunable looks of wall and floor), and
`FeedbackLayout`, the deterministic force layout of the closing feedback graph."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Tuple

from shared.instance import InstanceConfig, InstanceError

LAYOUT_CONTENT = "external-display/layout.json"

MIN_GAP_DEG = 25.0
GROUP_TERM_CAP = 16
R0 = 0.25
CLOUD_HALF_V = 0.27
SHARED_LANES = 3
SHARED_MIN_DU = 0.035
SHARED_LANE_V0 = 0.05
SHARED_LANE_DV = 0.06
GROUP_V = 0.5
GOLDEN_ANGLE_DEG = 137.508
POSTER_HALF_U = 0.0125          # with a poster slot, the slots whose spot lies in the box are skipped
POSTER_V_RANGE = (-0.27, -0.03)
EXCLUSION_MARGIN_M = 0.01       # a repelled position lands just past the edge, not on it
DEFAULT_SEATS = 5               # chairs around a group's circle


class LayoutError(ValueError):
    """The layout content is present but cannot be used."""


def cloud_half_u(min_gap_deg: float = MIN_GAP_DEG) -> float:
    """A cloud's u half-width: never wider than half the gap between two groups,
    so two clouds never overlap."""
    return min_gap_deg / 2.0 / 360.0


def home_angles(tables, ring_order=None, ring_offset_deg: float = 0.0) -> dict:
    """Even ring: home = offset + index * 360/N, index = position in `ring_order`
    (default: the tables as given). Only `tables` receive an angle."""
    order = list(ring_order) if ring_order else list(tables)
    n = len(order)
    if n == 0:
        return {}
    index = {nn: i for i, nn in enumerate(order)}
    return {nn: (ring_offset_deg + index[nn] * 360.0 / n) % 360.0
            for nn in tables if nn in index}


def max_drift_deg(n: int, min_gap_deg: float = MIN_GAP_DEG) -> float:
    if n <= 0:
        return 0.0
    return max(0.0, (360.0 / n - min_gap_deg) / 2.0)


def signed_delta_deg(a_deg: float, b_deg: float) -> float:
    """The shortest signed angle from a to b, in [-180, 180); exactly 180 is -180."""
    d = (b_deg - a_deg) % 360.0
    if d >= 180.0:
        d -= 360.0
    return d


def slot_offset(i: int, *, cap: int = GROUP_TERM_CAP, min_gap_deg: float = MIN_GAP_DEG,
                cloud_half_v: float = CLOUD_HALF_V, r0: float = R0) -> tuple[float, float]:
    """The (du, dv) offset of own-term slot `i` on the elliptical golden-angle spiral
    around its group's point."""
    phi = math.radians(i * GOLDEN_ANGLE_DEG)
    denom = max(cap - 1, 1)
    r = r0 + (1.0 - r0) * math.sqrt(i / denom)
    half_u = cloud_half_u(min_gap_deg)
    return r * math.cos(phi) * half_u, r * math.sin(phi) * cloud_half_v


def slot_pos(group_u: float, group_v: float, i: int, **kw) -> tuple[float, float]:
    du, dv = slot_offset(i, **kw)
    return (group_u + du) % 1.0, group_v + dv


def author_term_offset(person_i: int, person_n: int, k: int, *, person_r: float,
                       cap: int = GROUP_TERM_CAP, min_gap_deg: float = MIN_GAP_DEG,
                       cloud_half_v: float = CLOUD_HALF_V) -> tuple[float, float]:
    """A term with a known author grows radially outward from that person's own point,
    on the same ray as the person (angle 2*pi*person_i/person_n), so the group centre,
    the person and the term stay colinear. `person_r` is the person's orbit radius; the
    term starts there and grows past it, a second term by the same author further out."""
    angle = 2.0 * math.pi * person_i / max(person_n, 1)
    denom = max(cap - 1, 1)
    r = person_r + (1.0 - person_r) * math.sqrt((k + 1) / denom)
    half_u = cloud_half_u(min_gap_deg)
    return r * math.cos(angle) * half_u, r * math.sin(angle) * cloud_half_v


def author_term_pos(group_u: float, group_v: float, person_i: int, person_n: int, k: int,
                    **kw) -> tuple[float, float]:
    du, dv = author_term_offset(person_i, person_n, k, **kw)
    return (group_u + du) % 1.0, group_v + dv


def in_poster_box(du: float, dv: float, *, half_u: float = POSTER_HALF_U,
                  v_range: tuple[float, float] = POSTER_V_RANGE) -> bool:
    lo, hi = v_range
    return abs(du) <= half_u and lo <= dv <= hi


def circular_mean_u(angles_deg: list[float]) -> tuple[float, float]:
    """The vector average of a set of angles as a `u` in [0, 1) plus the mean vector's
    length (0..1); a length under 0.1 means the angles are too evenly spread."""
    if not angles_deg:
        return 0.0, 0.0
    sx = sum(math.cos(math.radians(d)) for d in angles_deg) / len(angles_deg)
    sy = sum(math.sin(math.radians(d)) for d in angles_deg) / len(angles_deg)
    length = math.hypot(sx, sy)
    if length == 0.0:
        return 0.0, 0.0
    mean_deg = math.degrees(math.atan2(sy, sx)) % 360.0
    return mean_deg / 360.0, length


def shared_term_u(angles_deg: list[float], first_table_angle_deg: float) -> float:
    """The circular mean, or the first table's angle when the mean vector is too short."""
    u, length = circular_mean_u(angles_deg)
    if length < 0.1:
        return (first_table_angle_deg % 360.0) / 360.0
    return u


def _circular_dist_u(a: float, b: float) -> float:
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d)


def assign_shared_lane(u: float, lane_us: dict, *, n_lanes: int = SHARED_LANES,
                       min_du: float = SHARED_MIN_DU) -> int:
    """The lowest lane with no term within `min_du` of `u`; if every lane conflicts,
    the lane with the fewest conflicts."""
    best_lane, best_conflicts = None, None
    for lane in range(n_lanes):
        conflicts = sum(1 for other in lane_us.get(lane, ()) if _circular_dist_u(u, other) < min_du)
        if conflicts == 0:
            return lane
        if best_conflicts is None or (conflicts, lane) < (best_conflicts, best_lane):
            best_lane, best_conflicts = lane, conflicts
    return best_lane if best_lane is not None else 0


def shared_lane_v(lane: int, *, v0: float = SHARED_LANE_V0, dv: float = SHARED_LANE_DV) -> float:
    return v0 + lane * dv


# --- the room: Layout ------------------------------------------------------------

def _need(data: Mapping, key: str, kind: type | tuple, where: str = "layout"):
    value = data.get(key)
    if not isinstance(value, kind) or isinstance(value, bool):
        raise LayoutError(f"{where}: {key!r} missing or of the wrong type")
    return value


def _number(value, where: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise LayoutError(f"{where}: not a number: {value!r}")
    return value


@dataclass(frozen=True)
class Layout:
    """One room. Walls are measured in metres (`s` along the wall from its left edge as
    seen from inside, `t` down from its top edge) and in panorama pixels (`walls_px`,
    the projector strips side by side); `px_per_m` converts between them."""
    px_per_m: float
    reference_h_px: float
    walls_px: tuple                      # ((segment, width_px), ...) in panorama order
    segments: Mapping                    # wall -> [segment, ...]; the first sets its x = 0
    walls_m: Mapping                     # wall -> {width, height, usable, door?, stairs?}
    groups: Mapping                      # table number -> (wall, s in metres)
    hint_t_m: float
    circle: Mapping                      # radius_m, person_disc_radius_m, centre_t_m, seat_angles_deg
    timer_walls: tuple
    timer_positions: Mapping             # wall -> {s, t}
    cues: Mapping = field(default_factory=dict)         # phase id -> what the wall shows
    milestones: Mapping = field(default_factory=dict)   # milestone name -> phase id
    floor: Mapping = field(default_factory=dict)        # width_m, depth_m, table_positions_m (all optional)
    goodbye_items: tuple = ()                           # ({"key", "url"}, ...) the goodbye QR codes
    segment_heights_px: tuple = ()                      # ((segment, px), ...) when stated

    # --- construction ---
    @classmethod
    def from_dict(cls, data: Mapping) -> "Layout":
        if not isinstance(data, Mapping):
            raise LayoutError("layout: not an object")
        walls_px, segment_heights = [], {}
        for entry in _need(data, "walls_px", list):
            if not isinstance(entry, (list, tuple)) or len(entry) not in (2, 3):
                raise LayoutError("layout: a walls_px entry is [name, width] or [name, width, height]")
            walls_px.append((str(entry[0]), _number(entry[1], "walls_px")))
            if len(entry) == 3:
                segment_heights[str(entry[0])] = _number(entry[2], "walls_px")
        walls_px = tuple(walls_px)
        names = {n for n, _ in walls_px}
        segments = {str(w): [str(s) for s in segs]
                    for w, segs in _need(data, "physical_wall_segments", dict).items()}
        for wall, segs in segments.items():
            if not segs or any(s not in names for s in segs):
                raise LayoutError(f"layout: wall {wall!r} names a segment that is not in walls_px")
        walls_m = {}
        for wall, cfg in _need(data, "walls_m", dict).items():
            if wall not in segments or not isinstance(cfg, dict):
                raise LayoutError(f"layout: walls_m names {wall!r}, which has no segments")
            entry = {"width": _number(cfg.get("width"), wall), "height": _number(cfg.get("height"), wall),
                     "usable": [(_number(lo, wall), _number(hi, wall)) for lo, hi in cfg.get("usable", [])]}
            for key in ("door", "stairs"):
                if key in cfg:
                    entry[key] = {"s0": _number(cfg[key]["s0"], wall), "s1": _number(cfg[key]["s1"], wall)}
            walls_m[wall] = entry
        groups = {}
        for table, spot in _need(data, "groups", dict).items():
            try:
                number = int(table)
                wall, s = spot
            except (TypeError, ValueError):
                raise LayoutError(f"layout: bad group entry {table!r}") from None
            if wall not in walls_m:
                raise LayoutError(f"layout: group {table!r} stands on {wall!r}, which is not a wall")
            groups[number] = (wall, _number(s, f"group {table}"))
        circle_in = _need(data, "group_circle", dict)
        angles = circle_in.get("seat_angles_deg")
        if angles is None:
            angles = [-90.0 + p * 72.0 for p in range(DEFAULT_SEATS)]
        circle = {"radius_m": _number(circle_in.get("radius_m"), "group_circle"),
                  "person_disc_radius_m": _number(circle_in.get("person_disc_radius_m", 0.0), "group_circle"),
                  "centre_t_m": _number(circle_in.get("centre_t_m"), "group_circle"),
                  "seat_angles_deg": tuple(float(_number(a, "group_circle")) for a in angles)}
        timer = _need(data, "timer", dict)
        positions = {str(w): {"s": _number(p["s"], "timer"), "t": _number(p["t"], "timer")}
                     for w, p in _need(timer, "positions", dict, "timer").items()}
        only_on = tuple(str(w) for w in _need(timer, "only_on", list, "timer"))
        if any(w not in positions or w not in walls_m for w in only_on):
            raise LayoutError("layout: a timer wall has no position or no wall entry")
        cues = data.get("cues", {})
        milestones = data.get("milestones", {})
        if not isinstance(cues, dict) or not isinstance(milestones, dict):
            raise LayoutError("layout: cues and milestones must be objects")
        floor = data.get("floor", {})
        items = data.get("goodbye_items", [])
        if not isinstance(floor, dict) or not isinstance(items, list):
            raise LayoutError("layout: floor must be an object and goodbye_items a list")
        table_positions = [{"table": int(_number(p.get("table"), "floor")),
                      "x_m": _number(p.get("x_m"), "floor"), "y_m": _number(p.get("y_m"), "floor")}
                     for p in floor.get("table_positions_m", []) if isinstance(p, dict)]
        floor = {key: _number(floor[key], "floor")
                 for key in ("width_m", "depth_m", "width_px", "depth_px") if key in floor}
        floor["table_positions_m"] = table_positions
        goodbye = tuple({"key": str(i.get("key")), "url": str(i.get("url"))}
                        for i in items if isinstance(i, dict) and i.get("key") and i.get("url"))
        return cls(px_per_m=_number(data.get("px_per_m"), "px_per_m"),
                   reference_h_px=_number(data.get("reference_h_px"), "reference_h_px"),
                   walls_px=walls_px, segments=segments, walls_m=walls_m, groups=groups,
                   hint_t_m=_number(_need(data, "hint_line", dict).get("t_m"), "hint_line"),
                   circle=circle, timer_walls=only_on, timer_positions=positions,
                   cues={str(k): dict(v) for k, v in cues.items()},
                   milestones={str(k): str(v) for k, v in milestones.items()},
                   floor=floor, goodbye_items=goodbye,
                   segment_heights_px=tuple(segment_heights.items()))

    @property
    def reference_w_px(self) -> float:
        return sum(width for _, width in self.walls_px)

    @property
    def group_tables(self) -> list[int]:
        return sorted(self.groups)

    def cue_for(self, phase_id: str) -> dict:
        return dict(self.cues.get(phase_id, {}))

    def milestone(self, name: str) -> Optional[str]:
        return self.milestones.get(name)

    # --- walls ---
    def physical_wall_offset_px(self, wall: str) -> float:
        """Panorama px offset of a wall's own x = 0: the offset of its first segment."""
        first = self.segments[wall][0]
        offset = 0.0
        for name, width in self.walls_px:
            if name == first:
                return offset
            offset += width
        raise ValueError(f"wall {wall!r}'s segment {first!r} not in walls_px")

    def usable_wall_width_m(self, wall: str) -> float:
        return sum(hi - lo for lo, hi in self.walls_m[wall]["usable"])

    def exclusion_zones_m(self, wall: str) -> list[tuple[float, float]]:
        cfg = self.walls_m.get(wall, {})
        return [(zone["s0"], zone["s1"]) for key in ("door", "stairs") if (zone := cfg.get(key))]

    def repel_out_of_zone(self, wall: str, s_m: float, *, margin_m: float = EXCLUSION_MARGIN_M) -> float:
        """Push `s_m` out of whichever exclusion zone it falls into, onto the nearer edge
        plus a small margin (a position exactly on the edge is one rounding from falling
        back inside). A position outside every zone is returned unchanged."""
        for s0, s1 in self.exclusion_zones_m(wall):
            if s0 < s_m < s1:
                return (s0 - margin_m) if (s_m - s0) <= (s1 - s_m) else (s1 + margin_m)
        return s_m

    # --- groups ---
    def group_wall_anchor_m(self, table: int) -> tuple[str, float]:
        """table -> (wall, metres from that wall's x = 0), pushed out of any exclusion zone."""
        try:
            wall, pos_m = self.groups[table]
        except KeyError:
            raise ValueError(f"wall anchor fixed mode has no wall assignment for table {table!r}") from None
        return wall, self.repel_out_of_zone(wall, pos_m)

    def group_wall_anchor_deg(self, table: int) -> float:
        """The wall anchor unrolled onto the panorama as an angle (angle/360 = u)."""
        wall, pos_m = self.group_wall_anchor_m(table)
        offset_px = self.physical_wall_offset_px(wall)
        pos_px = pos_m * self.px_per_m
        return (offset_px + pos_px) / self.reference_w_px * 360.0 % 360.0

    def fixed_wall_min_gap_deg(self, table: int, *, default: float = MIN_GAP_DEG) -> float:
        """A group's term cloud may use up to half the real angular gap to its nearest
        neighbour on the same wall; a group alone on its wall keeps `default`."""
        if table not in self.groups:
            return default
        wall, _ = self.groups[table]
        own_deg = self.group_wall_anchor_deg(table)
        gaps = [abs(signed_delta_deg(own_deg, self.group_wall_anchor_deg(other)))
                for other, (other_wall, _) in self.groups.items()
                if other != table and other_wall == wall]
        return min(gaps) if gaps else default

    def wall_anchor_from_u(self, table: int, u: float) -> tuple[str, float]:
        """The inverse of `group_wall_anchor_deg`: a live panorama fraction back onto
        (wall, metres), the wall taken from the table's own assignment."""
        try:
            wall = self.groups[table][0]
        except KeyError:
            raise ValueError(f"wall anchor fixed mode has no wall assignment for table {table!r}") from None
        offset_px = self.physical_wall_offset_px(wall)
        return wall, (u * self.reference_w_px - offset_px) / self.px_per_m

    def home_angles_fixed_wall(self, tables) -> dict:
        """Every table must have a wall assignment: a missing one raises rather than guesses."""
        homes = {}
        for nn in tables:
            try:
                table_no = int(nn)
            except (TypeError, ValueError):
                raise ValueError(f"wall anchor fixed mode needs a numeric table id, got {nn!r}") from None
            if table_no not in self.groups:
                raise ValueError(f"wall anchor fixed mode has no wall assignment for table {nn!r}")
            homes[nn] = self.group_wall_anchor_deg(table_no)
        return homes

    # --- timer, hint line, chair circle ---
    def master_timer_anchor_deg(self, wall: str) -> float:
        if wall not in self.timer_walls:
            raise ValueError(f"master timer only goes on an end wall ({self.timer_walls}), got {wall!r}")
        pos_m = self.repel_out_of_zone(wall, self.timer_positions[wall]["s"])
        offset_px = self.physical_wall_offset_px(wall)
        return (offset_px + pos_m * self.px_per_m) / self.reference_w_px * 360.0 % 360.0

    def wall_t_to_v(self, t_m: float) -> float:
        """Metres down from the top edge as a fraction of the panorama's height; every
        wall is top-aligned, so one scale serves all."""
        return t_m * self.px_per_m / self.reference_h_px

    def group_circle_seats(self, angle_deg: float) -> list[dict]:
        """The chair circle of a group on the wall, around the group's current angle."""
        deg_per_m = self.px_per_m / self.reference_w_px * 360.0
        radius = self.circle["radius_m"]
        centre_t_m = self.circle["centre_t_m"]
        seats = []
        for seat_angle_deg in self.circle["seat_angles_deg"]:
            theta = math.radians(seat_angle_deg)
            deg = (angle_deg + radius * math.cos(theta) * deg_per_m) % 360.0
            t_m = centre_t_m + radius * math.sin(theta)
            seats.append({"u": round(deg / 360.0, 6), "v": round(self.wall_t_to_v(t_m), 6)})
        return seats

    def master_timer_pos(self, wall: str) -> dict:
        deg = self.master_timer_anchor_deg(wall)
        t_m = self.timer_positions[wall]["t"]
        return {"u": round(deg / 360.0, 6), "v": round(self.wall_t_to_v(t_m), 6)}

    def page_geometry(self) -> dict:
        """What the pages need to lay themselves out, from this one room: the panorama's
        segments in px (`walls`), each physical wall in metres (`physical`: its last segment,
        the metres its earlier segments cover, doors and stairs), the group anchors, the
        timer positions, the floor and the goodbye QR codes."""
        ppm = self.px_per_m
        width_of = dict(self.walls_px)
        stated = dict(self.segment_heights_px)
        wall_of = {seg: wall for wall, segs in self.segments.items() for seg in segs}
        walls = []
        for name, width in self.walls_px:
            wall = wall_of.get(name)
            height_m = self.walls_m[wall]["height"] if wall in self.walls_m else self.reference_h_px / ppm
            height = stated.get(name, round(height_m * ppm, 6))
            walls.append({"name": name, "width": width, "height": height})
        physical = {}
        for wall, cfg in self.walls_m.items():
            segs = self.segments[wall]
            entry = {"segment": segs[-1], "first_segment": segs[0], "width_m": cfg["width"], "height_m": cfg["height"],
                     "shift_m": sum(width_of[name] for name in segs[:-1]) / ppm}
            for key in ("door", "stairs"):
                if key in cfg:
                    entry[key] = dict(cfg[key])
            physical[wall] = entry
        widths = {wall: cfg["width"] for wall, cfg in self.walls_m.items()}
        long_w = widths.get("right") or max(widths.values())
        end_w = widths.get("front") or min(widths.values())
        width_m, depth_m = self.floor.get("width_m", long_w), self.floor.get("depth_m", end_w)
        # The canvas is round(metres x px/m) unless the layout states its pixel size: a room
        # measured in pixels (the original's 3710 x 2015) is not always a whole-pixel multiple
        # of its metres, and one pixel off makes every floor sheet undiffable (#382).
        floor = {"width_m": width_m, "depth_m": depth_m,
                 "width_px": self.floor.get("width_px", round(width_m * ppm)),
                 "depth_px": self.floor.get("depth_px", round(depth_m * ppm)),
                 "end_wall_width_m": end_w, "left_wall_width_m": widths.get("left", long_w),
                 "table_positions_m": list(self.floor.get("table_positions_m", []))}
        return {"px_per_m": ppm, "reference_h_px": self.reference_h_px, "walls": walls,
                "physical": physical,
                "groups": {str(t): list(self.group_wall_anchor_m(t)) for t in self.group_tables},
                "timer": {"walls": list(self.timer_walls),
                          "positions": {w: dict(p) for w, p in self.timer_positions.items()}},
                "hint_t_m": self.hint_t_m, "floor": floor,
                "goodbye_items": [dict(i) for i in self.goodbye_items]}

    def hint_line_pos(self, wall: str) -> dict:
        """The hint line, once per wall, at the wall's centre moved off any exclusion zone."""
        centre_m = self.repel_out_of_zone(wall, self.walls_m[wall]["width"] / 2.0)
        offset_px = self.physical_wall_offset_px(wall)
        deg = (offset_px + centre_m * self.px_per_m) / self.reference_w_px * 360.0 % 360.0
        return {"u": round(deg / 360.0, 6), "v": round(self.wall_t_to_v(self.hint_t_m), 6)}


# The generic room: four equal walls of 8 m, two groups on each, a timer on the two end walls.
# The floor is 11 x 11 m, the smallest square in which eight seat rings (1.6 m outer radius)
# stand apart on a 3.6 m raster: every table has a fixed spot on the edge its wall unfolds to
# (front: left, right: top, back: right, left: bottom), as the example instance does.
_DEFAULT_FLOOR_SPOTS_M = {1: (1.9, 9.1), 2: (1.9, 5.5), 3: (1.9, 1.9), 4: (5.5, 1.9),
                          5: (9.1, 1.9), 6: (9.1, 5.5), 7: (9.1, 9.1), 8: (5.5, 9.1)}
_DEFAULT = {
    "px_per_m": 100.0,
    "reference_h_px": 400,
    "walls_px": [["front", 800], ["right", 800], ["back", 800], ["left", 800]],
    "physical_wall_segments": {"front": ["front"], "right": ["right"], "back": ["back"], "left": ["left"]},
    "walls_m": {wall: {"width": 8.0, "height": 4.0, "usable": [[0.0, 8.0]]}
                for wall in ("front", "right", "back", "left")},
    "groups": {"1": ["front", 2.0], "2": ["front", 6.0], "3": ["right", 2.0], "4": ["right", 6.0],
               "5": ["back", 2.0], "6": ["back", 6.0], "7": ["left", 2.0], "8": ["left", 6.0]},
    "hint_line": {"t_m": 0.6},
    "floor": {"width_m": 11.0, "depth_m": 11.0,
              "table_positions_m": [{"table": t, "x_m": x, "y_m": y}
                                    for t, (x, y) in _DEFAULT_FLOOR_SPOTS_M.items()]},
    "group_circle": {"radius_m": 0.5, "person_disc_radius_m": 0.17, "centre_t_m": 2.2},
    "timer": {"only_on": ["front", "back"],
              "positions": {"front": {"s": 4.0, "t": 1.0}, "back": {"s": 4.0, "t": 1.0}}},
}


def default_layout() -> Layout:
    return Layout.from_dict(_DEFAULT)


def load_layout(instance: InstanceConfig | None) -> Layout:
    """`external-display/layout.json` from the instance content; the generic default when
    there is no instance or no such file. A file that exists but cannot be read raises
    `LayoutError`: a wrong wall is worse than an obvious failure."""
    if instance is None:
        return default_layout()
    try:
        path = instance.content(LAYOUT_CONTENT)
    except InstanceError:
        return default_layout()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise LayoutError(f"{LAYOUT_CONTENT}: {type(e).__name__}") from e
    return Layout.from_dict(data)


# --- Room Look: live-tunable looks of wall and floor --------------------------------
#
# Every field starts unset (None): the pages keep their own accepted defaults until the
# desk changes one. field -> (min, max, allow_zero). A brightness or alpha may be 0; every
# size must stay strictly positive (0 is a broken size, not a smaller one). Fields ending
# in _FACTOR scale the page's own default, so 1.0 means unchanged.
ROOM_LOOK_FIELDS = {
    # floor: chair circle and the QR / object marker
    "CHAIR_R_M": (0.3, 2.0, False),
    "MARKER_R_M": (0.2, 3.0, False),
    "QR_CM": (10.0, 80.0, False),
    # floor: warm light pool
    "LIGHT_RADIUS_M": (0.5, 4.0, False),
    "LIGHT_BRIGHTNESS": (0.0, 1.0, True),
    # floor: chair-circle outline
    "RING_ALPHA": (0.0, 1.0, True),
    "RING_WIDTH_PX": (1.0, 20.0, False),
    # floor: chair position mark
    "CHAIR_MARK_WIDTH_CM": (10.0, 100.0, False),
    "CHAIR_MARK_HEIGHT_CM": (10.0, 100.0, False),
    "CHAIR_MARK_BRIGHTNESS": (0.0, 1.0, True),
    "CHAIR_MARK_FEATHER_CM": (0.0, 30.0, True),
    # wall: the sky
    "SKY_BRIGHTNESS": (0.0, 1.0, True),
    "SKY_FULL_HEIGHT_M": (0.0, 4.5, True),
    "SKY_FADE_HEIGHT_M": (0.0, 4.5, True),
    # floor and wall together: the start grid
    "GRID_BRIGHTNESS": (0.0, 1.0, True),
    "GRID_LINE_WIDTH_PX": (0.0, 20.0, False),
    "GRID_PITCH_M": (0.0, 3.0, False),
    # wall graph, relative factors
    "TERM_FONT_FACTOR": (0.2, 3.0, False),
    "THEME_FONT_FACTOR": (0.2, 3.0, False),
    "TERM_GROWTH_FACTOR": (0.0, 3.0, True),
    "EDGE_PERSON_WIDTH_FACTOR": (0.2, 3.0, False),
    "EDGE_PERSON_OPACITY_FACTOR": (0.0, 3.0, True),
    "EDGE_THEME_WIDTH_FACTOR": (0.2, 3.0, False),
    "EDGE_THEME_OPACITY_FACTOR": (0.0, 3.0, True),
    "RING_MARGIN_FACTOR": (0.2, 3.0, False),
    "LABEL_GAP_FACTOR": (0.2, 3.0, False),
    "CLOUD_WIDTH_FACTOR": (0.2, 3.0, False),
    "PERSON_SYMBOL_FACTOR": (0.2, 3.0, False),
    # the moving grid shown while the room changes mode; the enable flag and the easing
    # index are numeric fields with a small range, so there is one validation path
    "GRID_TRANSITION_ENABLED": (0.0, 1.0, True),
    "GRID_TRANSITION_DURATION_S": (0.5, 15.0, False),
    "GRID_TRANSITION_SPEED": (0.1, 5.0, False),
    "GRID_TRANSITION_DIRECTION_DEG": (0.0, 360.0, True),
    "GRID_TRANSITION_FADE_IN_S": (0.0, 5.0, True),
    "GRID_TRANSITION_FADE_OUT_S": (0.0, 8.0, True),
    "GRID_TRANSITION_BRIGHTNESS": (0.0, 1.0, True),
    "GRID_TRANSITION_EASING": (0.0, 2.0, True),
    # floor: the big ring ellipse (metres, 0..1)
    "BIG_RING_A_M": (2.0, 7.0, False),
    "BIG_RING_B_M": (1.5, 4.5, False),
    "BIG_RING_BAND_WIDTH_M": (0.1, 2.0, False),
    "BIG_RING_FEATHER_M": (0.0, 1.0, True),
    "BIG_RING_BRIGHTNESS": (0.0, 1.0, True),
    "BIG_RING_INNER_FILL_FACTOR": (0.0, 1.0, True),
    "BIG_RING_INNER_FILL_FACTOR_Q8": (0.0, 1.0, True),
    "BIG_RING_FADE_IN_S": (0.0, 10.0, True),
    # wall: posters, hint line, closing screen
    "POSTER_SIZE_FACTOR": (0.2, 3.0, False),
    "HINT_SIZE_FACTOR": (0.2, 3.0, False),
    "HINT_T_M": (0.0, 2.0, True),
    "GOODBYE_QR_START_S_M": (0.0, 5.7, True),
    "LEGEND_FRONT_S_M": (0.0, 6.0, True),
    # wall: anonymous speaker dots of the feedback graph
    "FEEDBACK_SPEAKER_DOT_PX": (2.0, 40.0, False),
    "FEEDBACK_SPEAKER_LINE_WIDTH_PX": (0.2, 10.0, False),
    "FEEDBACK_SPEAKER_LINE_OPACITY": (0.0, 1.0, True),
    "POSTER_TITLE_STROKE_EM": (0.0, 0.1, True),
}

# String fields, validated by pattern: a #hex colour (3-8 digits) or rgb()/rgba().
COLOR_FIELDS = {"SKY_COLOR", "BIG_RING_CORE_COLOR", "BIG_RING_EDGE_COLOR"}
COLOR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([0-9.,\s%]+\))$")

# A second look profile for the feedback rounds: the same sliders for sky, grid and floor
# light, stored as flat FB_<FIELD> keys next to the workshop fields.
FEEDBACK_PREFIX = "FB_"
FEEDBACK_EXTRA_FIELDS = {
    "GRID_ON": (0.0, 1.0, True),
    "LIGHT_FACTOR": (0.2, 3.0, False),
}
FEEDBACK_PROFILE_FIELDS = (
    "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M", "SKY_COLOR",
    "GRID_ON", "GRID_BRIGHTNESS",
    "LIGHT_FACTOR", "LIGHT_BRIGHTNESS", "LIGHT_RADIUS_M", "RING_ALPHA", "RING_WIDTH_PX",
    "BIG_RING_BRIGHTNESS", "BIG_RING_INNER_FILL_FACTOR",
)
FEEDBACK_DEFAULTS = {
    "SKY_BRIGHTNESS": 1.0, "SKY_FULL_HEIGHT_M": 1.2, "SKY_FADE_HEIGHT_M": 2.5,
    "GRID_ON": 0.0, "LIGHT_FACTOR": 1.3,
}


def default_feedback_look() -> dict:
    """The feedback profile's start state: every FB_<field> unset."""
    return {FEEDBACK_PREFIX + k: None for k in FEEDBACK_PROFILE_FIELDS}


def default_room_look() -> dict:
    """The shape every page assumes when no override exists: every field None."""
    return {k: None for k in (*ROOM_LOOK_FIELDS, *COLOR_FIELDS)} | default_feedback_look()


def validate_room_look(field: str, value):
    """Raises `ValueError` on an unknown field or an out-of-range or malformed value.
    Returns a float for a numeric field, the validated string for a colour field."""
    if isinstance(field, str) and field.startswith(FEEDBACK_PREFIX):
        base = field[len(FEEDBACK_PREFIX):]
        if base not in FEEDBACK_PROFILE_FIELDS:
            raise ValueError(f"unknown feedback room-look field {field!r}")
        if base in FEEDBACK_EXTRA_FIELDS:
            lo, hi, allow_zero = FEEDBACK_EXTRA_FIELDS[base]
            try:
                v = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{field}: value must be a number, got {value!r}")
            if not ((lo <= v <= hi) if allow_zero else (lo < v <= hi)):
                raise ValueError(f"{field}: value must be within {lo}..{hi}, got {v!r}")
            return v
        return validate_room_look(base, value)
    if field in COLOR_FIELDS:
        if not isinstance(value, str) or not COLOR_RE.match(value):
            raise ValueError(f"{field}: value must be a #hex or rgb()/rgba() colour, got {value!r}")
        return value
    if field not in ROOM_LOOK_FIELDS:
        raise ValueError(f"unknown room-look field {field!r}")
    lo, hi, allow_zero = ROOM_LOOK_FIELDS[field]
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field}: value must be a number, got {value!r}")
    ok = (lo <= v <= hi) if allow_zero else (lo < v <= hi)
    if not ok:
        bound = f"{lo}..{hi}" + ("" if allow_zero else f" (exclusive of {lo})")
        raise ValueError(f"{field}: value must be within {bound}, got {v!r}")
    return v


# --- the feedback graph: a deterministic force layout ---------------------------------

# sizes the wall page draws with (reference px)
TERM_FONT_PX = 22.0
TERM_WEIGHT_STEP_PX = 2.0
TERM_WEIGHT_CAP_PX = 12.0
THEME_FONT_PX = 36.0
FB_POSTER_HALF_U = 0.0175         # half width of the poster box the page draws, as a fraction of u
# the frozen poster as the page draws it in the feedback round, centred on the group point;
# POSTER_DV is that box in v
POSTER_DV = (-0.135, 0.135)
POSTER_PAD_PX = 22.0              # a label never merely touches a poster
CHAR_W = 0.62                     # mean glyph width / font size (bold-ish sans)
LABEL_GAP_PX = 16.0               # min gap between two label boxes
BAND_TOP_V, BAND_BOTTOM_V = 0.07, 0.86   # the visible band (1000-px walls end at 0.95)
THEME_V = 0.30                    # theme labels sit at poster height, in the gaps
# a term never stands at or above its theme heading: the page draws the heading above the
# anchor dot, so a member's box top stays this far below the anchor.
MEMBER_TOP_GAP_PX = 16.0
ITERATIONS = 320
SETTLE_ITERATIONS = 80
SIM_EDGE_MIN = 0.80               # term-term edge only when this similar ...
SIM_EDGE_MAX_DU = 0.06            # ... and close on the wall (no line across the room)
SIM_EDGES_PER_TERM = 2
K_ATT_HOT, K_ATT_COLD = 0.08, 0.03   # pull to the own theme



def term_font_px(weight) -> float:
    w = weight if isinstance(weight, (int, float)) else 1
    return TERM_FONT_PX + min(TERM_WEIGHT_CAP_PX, TERM_WEIGHT_STEP_PX * max(0.0, w - 2))


def label_half(label: str, font_px: float) -> Tuple[float, float]:
    """Half width/height of a label box (dot + text below it)."""
    return (max(CHAR_W * font_px * len(label or "") / 2.0, 10.0) + 4.0, font_px * 0.95 + 6.0)


def _wrap_dx(a: float, b: float) -> float:
    """The ring seam (x 0 and the full width) is a real wall corner, and no label or theme
    cluster may span it -- distances are measured along the strip, never across the seam (a
    member edge across the seam would otherwise run the whole width of the room)."""
    return b - a


def _push_out(x, y, hw, hh, box) -> Tuple[float, float]:
    """Move (x, y) with half size (hw, hh) out of a fixed box along the shorter axis."""
    bx, by, bhw, bhh = box
    dx = _wrap_dx(bx, x)
    ox = hw + bhw - abs(dx)
    oy = hh + bhh - abs(y - by)
    if ox <= 0 or oy <= 0:
        return x, y
    ox, oy = ox + 2.0, oy + 2.0     # land just clear of the box, never on its edge
    if ox <= oy:
        return x + (ox if dx >= 0 else -ox), y
    return x, y + (oy if y >= by else -oy)


def _load(th: dict, size_of) -> float:
    """A theme's room need: the summed label areas of its terms (+ gap)."""
    return sum((2 * hw + LABEL_GAP_PX) * (2 * hh + LABEL_GAP_PX) for hw, hh in
               (size_of(w) for w in th.get("term_ids", []))) or 1.0



class FeedbackLayout:
    """The closing feedback graph is no group ring: the whole wrap-around room strip is the
    canvas (u 0..1, all walls as one band). Themes sit in the gaps between the frozen
    posters, widest gap first; terms repel each other by their text size, are pulled to
    their theme anchor and, weakly, to similar terms. Poster rectangles, door and stair
    zones and theme labels block; every label lies fully on ONE wall and inside the visible
    band. Every term lies on the same wall as its theme: each theme owns an x range on one
    wall, terms are clamped into it. Deterministic and warm-started from the previous
    positions: the same input gives the same positions, a new term moves the others little.

    Pure geometry in reference pixels of the panorama; no I/O, no clock."""

    def __init__(self, geometry: Layout) -> None:
        self.geometry = geometry
        self.W = float(sum(w for _, w in geometry.walls_px))
        self.H = float(geometry.reference_h_px)
        # interior wall boundaries in px (the seam at 0 and the full width is the canvas edge)
        self.separators = [float(sum(w for _, w in geometry.walls_px[:i + 1]))
                           for i in range(len(geometry.walls_px) - 1)]

    def clamp_to_wall(self, x: float, half_w: float) -> float:
        """Clamp x so that the box lies fully on one wall and inside
        the canvas (the canvas edge is the ring seam -- a label never straddles it either)."""
        if half_w * 2 >= self.W:
            return x
        x = min(max(x, half_w), self.W - half_w)
        for sep in self.separators:
            if x - half_w < sep < x + half_w:
                left, right = sep - half_w - 1.0, sep + half_w + 1.0
                x = left if abs(x - left) <= abs(x - right) else right
        return min(max(x, half_w), self.W - half_w)

    def zone_boxes(self) -> List[Tuple[float, float, float, float]]:
        """Door and stair zones of the layout as full-height blocking boxes: the page keeps
        every label off them too."""
        out = []
        for wall, (x0, x1) in ((w, z) for w in self.geometry.segments
                               for z in self.geometry.exclusion_zones_m(w)):
            off = self.geometry.physical_wall_offset_px(wall)
            a, b = off + x0 * self.geometry.px_per_m, off + x1 * self.geometry.px_per_m
            out.append(((a + b) / 2.0, self.H / 2.0, (b - a) / 2.0 + 6.0, self.H))
        return out

    def poster_boxes(self, group_us: List[float]) -> List[Tuple[float, float, float, float]]:
        """(cx, cy, half_w, half_h) of every frozen poster, padded."""
        gv = GROUP_V
        top, bottom = (gv + POSTER_DV[0]) * self.H, (gv + POSTER_DV[1]) * self.H
        hw = FB_POSTER_HALF_U * self.W + POSTER_PAD_PX
        hh = (bottom - top) / 2.0 + POSTER_PAD_PX
        return [((u % 1.0) * self.W, (top + bottom) / 2.0, hw, hh) for u in group_us]

    def gap_anchors(self, n: int, group_us: List[float]) -> List[float]:
        """`n` x positions (px) in the gaps between the posters: widest gap first, a second
        anchor in a gap only once every wider gap has one per its width (largest remainder);
        within a gap the anchors are spread evenly. No posters -> an even spread."""
        if n <= 0:
            return []
        xs = sorted((u % 1.0) * self.W for u in group_us)
        if not xs:
            return [(k + 0.5) * self.W / n for k in range(n)]
        # the gaps between neighbouring posters, plus the two ends of the strip (the seam is a
        # wall corner: the free stretch around it is two gaps, one per wall)
        gaps = [(0.0, xs[0])] + [(xs[i], xs[i + 1] - xs[i]) for i in range(len(xs) - 1)] + [(xs[-1], self.W - xs[-1])]
        alloc = [0] * len(gaps)
        for _ in range(n):       # D'Hondt: the gap with the most room per anchor gets the next one
            i = max(range(len(gaps)), key=lambda i: (gaps[i][1] / (alloc[i] + 1), -i))
            alloc[i] += 1
        out = []
        for (a, w), m in zip(gaps, alloc):
            for j in range(m):
                out.append(a + w * (j + 1) / (m + 1))
        return sorted(out)

    def physical_walls(self) -> List[Tuple[str, float, float]]:
        """(name, x0, x1) of every PHYSICAL wall in reference px (strip + front = front)."""
        out = []
        for wall in self.geometry.segments:
            x0 = self.geometry.physical_wall_offset_px(wall)
            w = sum(px for name, px in self.geometry.walls_px if name in self.geometry.segments[wall])
            out.append((wall, float(x0), float(x0 + w)))
        return sorted(out, key=lambda r: r[1])

    def wall_of_x(self, x: float) -> str:
        """The physical wall a reference-px x lies on (a split wall counts as one)."""
        for name, a, b in self.physical_walls():
            if a <= x < b:
                return name
        return self.physical_walls()[-1][0]

    def clamp_region(self, x: float, half_w: float, a: float, b: float) -> float:
        """Clamp a label centre into [a, b] (one wall's sub-range) so that the box lies fully
        inside it and never straddles a wall-segment separator (strip|front). Picks the
        nearest feasible separator-free piece; a label wider than every piece takes the
        widest one, centred."""
        cuts = [a] + [sp for sp in self.separators if a < sp < b] + [b]
        pieces = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
        best = None
        for p0, p1 in pieces:
            if p1 - p0 < 2 * half_w + 2.0:
                continue
            c = min(max(x, p0 + half_w + 1.0), p1 - half_w - 1.0)   # 1 px clear: survives the u rounding
            if best is None or abs(c - x) < abs(best - x):
                best = c
        if best is None:
            p0, p1 = max(pieces, key=lambda p: p[1] - p[0])
            best = (p0 + p1) / 2.0
        return best

    def theme_regions(self, themes: List[dict], group_us: List[float], size_of) -> Dict[str, Tuple[str, float, float]]:
        """Every theme owns a contiguous x range on ONE physical wall; its terms stay
        inside it (so theme and terms always share a wall, the page draws the edge on every
        per-wall view). Walls by free width (wall minus poster/door/stair columns):
        first one theme per wall (the heaviest theme on the roomiest wall), then each further
        theme on the wall with the most free width per load. A wall with k themes is split
        in k ranges proportional to their load, in theme order. Deterministic."""
        walls = self.physical_walls()
        blocks = self.poster_boxes(group_us) + self.zone_boxes()
        free = {}
        for name, a, b in walls:
            used = sum(max(0.0, min(b, bx + bhw) - max(a, bx - bhw)) for bx, _by, bhw, _bhh in blocks)
            free[name] = max(1.0, (b - a) - 0.5 * used)   # a poster column still has room above/below
        loads = {th["id"]: _load(th, size_of) for th in themes}
        order = sorted(range(len(themes)), key=lambda i: (-loads[themes[i]["id"]], i))
        assigned: Dict[str, List[int]] = {name: [] for name, _a, _b in walls}
        load_on = {name: 0.0 for name, _a, _b in walls}
        by_free = sorted((name for name, _a, _b in walls), key=lambda n: (-free[n], n))
        for k, i in enumerate(order):
            if k < len(by_free):
                name = by_free[k]
            else:
                name = max(by_free, key=lambda n: (free[n] / (load_on[n] + loads[themes[i]["id"]]), -by_free.index(n)))
            assigned[name].append(i)
            load_on[name] += loads[themes[i]["id"]]
        out: Dict[str, Tuple[str, float, float]] = {}
        for name, a, b in walls:
            idx = sorted(assigned[name])
            total = sum(loads[themes[i]["id"]] for i in idx) or 1.0
            x = a
            for i in idx:
                w = (b - a) * loads[themes[i]["id"]] / total
                out[themes[i]["id"]] = (name, x, x + w)
                x += w
        return out

    def _anchor_in_region(self, a: float, b: float, hw: float, group_us: List[float]) -> float:
        """The theme anchor x inside [a, b]: the centre of the widest poster/zone-free gap
        (a theme sits between the posters), clamped so its label fits the range."""
        cols = sorted((bx - bhw, bx + bhw) for bx, _by, bhw, _bhh in self.poster_boxes(group_us) + self.zone_boxes())
        gaps, x = [], a
        for c0, c1 in cols:
            if c1 <= a or c0 >= b:
                continue
            if c0 > x:
                gaps.append((x, c0))
            x = max(x, c1)
        if x < b:
            gaps.append((x, b))
        mid = (a + b) / 2.0
        if gaps:
            g0, g1 = max(gaps, key=lambda g: (min(g[1] - g[0], 2 * hw + 40.0), -abs((g[0] + g[1]) / 2 - mid)))
            mid = (g0 + g1) / 2.0
        return self.clamp_region(mid, hw, a, b)

    def layout(self, terms: List[dict], themes: List[dict], group_us: List[float], *,
               prev: Optional[Dict[str, Tuple[float, float]]] = None,
               prev_theme: Optional[Dict[str, str]] = None,
               similarity=None, vector_of=None) -> dict:
        """terms: [{id, label, weight}] in arrival order; themes: [{id, name, term_ids}].
        prev: the last positions {id: (u, v)}; prev_theme: the last result's `term_theme`
        ({term id: theme name}) -- a term whose theme changed is not warm-started.
        Returns {"terms": {id: {u, v}}, "themes": {id: {u, v}}, "links": [{a, b}],
        "term_theme": {id: name}}."""
        prev = prev or {}
        prev_theme = prev_theme or {}
        posters = self.poster_boxes(group_us) + self.zone_boxes()
        y_lo, y_hi = BAND_TOP_V * self.H, BAND_BOTTOM_V * self.H
        ids = [t["id"] for t in terms]
        size = {t["id"]: label_half(t.get("label", ""), term_font_px(t.get("weight", 1))) for t in terms}
        theme_of = {w: th["id"] for th in themes for w in th.get("term_ids", []) if w in size}
        name_of = {th["id"]: th.get("name", "") for th in themes}

        # themes on their own wall range (region), the anchor in a gap of it
        regions = self.theme_regions([dict(th, term_ids=[w for w in th.get("term_ids", []) if w in size])
                                 for th in themes], group_us, lambda w: size[w])
        th_pos: Dict[str, Tuple[float, float]] = {}
        th_box: Dict[str, Tuple[float, float, float, float]] = {}
        for th in themes:
            hw, hh = label_half(th.get("name", ""), THEME_FONT_PX)
            _wall, ra, rb = regions[th["id"]]
            x, y = self._anchor_in_region(ra, rb, hw, group_us), THEME_V * self.H
            for box in posters:
                x, y = _push_out(x, y, hw, hh, box)
            x = self.clamp_region(x, hw, ra, rb)
            th_pos[th["id"]] = (x, y)
            th_box[th["id"]] = (x, y, hw, hh)

        def y_min(tid):
            """The lowest allowed centre y -- below the own theme anchor (+gap)."""
            th = theme_of.get(tid)
            base = y_lo + size[tid][1]
            if th is None:
                return base
            return max(base, th_pos[th][1] + MEMBER_TOP_GAP_PX + size[tid][1])

        def region_of(tid):
            th = theme_of.get(tid)
            if th is None:
                return 0.0, self.W
            return regions[th][1], regions[th][2]

        # terms: warm start only when the theme is unchanged and the old spot is still in the
        # own range (calm); otherwise start at the own theme / in a gap
        loose = self.gap_anchors(max(1, min(len(ids), 8)), group_us)
        pos: Dict[str, List[float]] = {}
        warm_ids = set()
        k_in_theme: Dict[str, int] = {}
        for i, tid in enumerate(ids):
            th = theme_of.get(tid)
            ra, rb = region_of(tid)
            if tid in prev and prev_theme.get(tid) == (name_of.get(th) if th else None) \
                    and ra <= prev[tid][0] * self.W <= rb:
                pos[tid] = [prev[tid][0] * self.W, prev[tid][1] * self.H]
                warm_ids.add(tid)
                continue
            if th is not None:
                k = k_in_theme.get(th, 0)
                k_in_theme[th] = k + 1
                ang = k * 2.39996              # golden angle: a deterministic spiral
                r = 70.0 + 26.0 * math.sqrt(k)
                ax, ay = th_pos[th]
                pos[tid] = [self.clamp_region(ax + 1.6 * r * math.cos(ang), size[tid][0], ra, rb),
                            ay + 60.0 + r * abs(math.sin(ang))]
            else:
                ax = loose[i % len(loose)]
                pos[tid] = [ax + 40.0 * ((i // len(loose)) % 3 - 1), 0.55 * self.H + 45.0 * (i // len(loose) % 5)]

        # similar-term links (meaningful edges only), fixed for this input
        links: List[dict] = []
        if similarity is not None and vector_of is not None:
            cand = []
            for i, a in enumerate(ids):
                va = vector_of(a)
                if va is None:
                    continue
                for b in ids[i + 1:]:
                    vb = vector_of(b)
                    if vb is None:
                        continue
                    try:
                        s = float(similarity(va, vb))
                    except Exception:   # noqa: BLE001 -- a broken vector never breaks the wall
                        continue
                    if s >= SIM_EDGE_MIN:
                        cand.append((-s, a, b))
            deg: Dict[str, int] = {}
            for _s, a, b in sorted(cand):
                if deg.get(a, 0) < SIM_EDGES_PER_TERM and deg.get(b, 0) < SIM_EDGES_PER_TERM:
                    links.append({"a": a, "b": b})
                    deg[a] = deg.get(a, 0) + 1
                    deg[b] = deg.get(b, 0) + 1

        fixed = posters + list(th_box.values())
        n = len(ids)
        # calm (354): with a warm start only a short, cool settle runs -- a new term finds
        # room, the others shift only as far as it pushes them
        warm = len(warm_ids)
        start = int(ITERATIONS * 0.85) if warm and warm >= len(ids) - 2 else 0
        for it in range(start, ITERATIONS):
            cool = 1.0 - it / ITERATIONS
            disp = {tid: [0.0, 0.0] for tid in ids}
            # pairwise repulsion by text box overlap (with a gap)
            for i in range(n):
                a = ids[i]
                ax, ay = pos[a]
                ahw, ahh = size[a]
                for j in range(i + 1, n):
                    b = ids[j]
                    bx, by = pos[b]
                    bhw, bhh = size[b]
                    dx = _wrap_dx(ax, bx)
                    dy = by - ay
                    ox = ahw + bhw + LABEL_GAP_PX - abs(dx)
                    oy = ahh + bhh + LABEL_GAP_PX - abs(dy)
                    if ox > 0 and oy > 0:
                        if ox / (ahw + bhw) < oy / (ahh + bhh):
                            s = 0.6 * ox * ((1 if dx >= 0 else -1) if dx != 0 else (1 if i % 2 else -1))
                            disp[a][0] -= s
                            disp[b][0] += s
                        else:
                            s = 0.6 * oy * ((1 if dy >= 0 else -1) if dy != 0 else (1 if i % 2 else -1))
                            disp[a][1] -= s
                            disp[b][1] += s
            # attraction: to the own theme anchor (below its label), to similar terms
            for tid in ids:
                th = theme_of.get(tid)
                if th is not None:
                    tx, ty = th_pos[th]
                    ty += th_box[th][3] + size[tid][1] + 8.0
                    k_att = K_ATT_HOT * cool + K_ATT_COLD   # strong, never fades out
                    disp[tid][0] += k_att * _wrap_dx(pos[tid][0], tx)
                    disp[tid][1] += k_att * (ty - pos[tid][1])
            for ln in links:
                a, b = ln["a"], ln["b"]
                dx = _wrap_dx(pos[a][0], pos[b][0])
                dy = pos[b][1] - pos[a][1]
                dx, dy = 0.01 * cool * dx, 0.01 * cool * dy
                disp[a][0] += dx
                disp[a][1] += dy
                disp[b][0] -= dx
                disp[b][1] -= dy
            if it >= ITERATIONS - SETTLE_ITERATIONS:   # the last passes: overlap removal only
                for tid in ids:
                    th = theme_of.get(tid)
                    if th is not None:
                        tx, ty = th_pos[th]
                        ty += th_box[th][3] + size[tid][1] + 8.0
                        disp[tid][0] -= (K_ATT_HOT * cool + K_ATT_COLD) * _wrap_dx(pos[tid][0], tx)
                        disp[tid][1] -= (K_ATT_HOT * cool + K_ATT_COLD) * (ty - pos[tid][1])
            lim = 40.0 * cool + 6.0
            for tid in ids:
                dx, dy = disp[tid]
                m = math.hypot(dx, dy)
                if m > lim:
                    dx, dy = dx * lim / m, dy * lim / m
                x, y = pos[tid][0] + dx, pos[tid][1] + dy
                hw, hh = size[tid]
                for box in fixed:            # posters + theme labels block
                    x, y = _push_out(x, y, hw, hh, box)
                y = min(max(y, y_min(tid)), y_hi - hh)   # below the own heading
                ra, rb = region_of(tid)
                x = self.clamp_region(self.clamp_to_wall(x, hw), hw, ra, rb)   # own theme's wall range
                pos[tid] = [x, y]
        # final hard constraints (deterministic, greedy in arrival order): one wall per label,
        # never on a poster / theme label / an already placed label -- a label still in
        # conflict takes the nearest free spot on a small spiral of candidates.
        def free(x, y, hw, hh, placed):
            if x - hw < 0 or x + hw > self.W or any(x - hw < sp < x + hw for sp in self.separators):
                return False
            if y - hh < y_lo or y + hh > y_hi:
                return False
            for bx, by, bhw, bhh in fixed:
                if abs(x - bx) < hw + bhw and abs(y - by) < hh + bhh:
                    return False
            for bx, by, bhw, bhh in placed:
                if abs(x - bx) < hw + bhw + LABEL_GAP_PX / 2 and abs(y - by) < hh + bhh + LABEL_GAP_PX / 2:
                    return False
            return True

        out_terms = {}
        placed: List[Tuple[float, float, float, float]] = []
        for tid in ids:
            hw, hh = size[tid]
            ra, rb = region_of(tid)
            th = theme_of.get(tid)
            # first the theme's own range, then its whole wall -- never another wall
            wall_rng = next(((a, b) for name, a, b in self.physical_walls() if name == regions[th][0]), (ra, rb)) \
                if th is not None else (0.0, self.W)
            x0 = self.clamp_region(self.clamp_to_wall(pos[tid][0], hw), hw, ra, rb)
            ylo_t = y_min(tid)                               # below the own heading
            y0 = min(max(pos[tid][1], ylo_t), y_hi - hh)
            best = (x0, y0) if free(x0, y0, hw, hh, placed) else None
            for a_, b_ in ((ra, rb), wall_rng):
                if best is not None:
                    break
                for r in range(1, 80):
                    for k in range(16):
                        a = k * math.pi / 8
                        x = self.clamp_region(x0 + math.cos(a) * r * 14.0, hw, a_, b_)
                        y = min(max(y0 + math.sin(a) * r * 9.0, ylo_t), y_hi - hh)
                        if free(x, y, hw, hh, placed):
                            best = (x, y)
                            break
                    if best is not None:
                        break
            best = best or (x0, y0)
            placed.append((best[0], best[1], hw, hh))
            out_terms[tid] = {"u": round(best[0] / self.W, 6), "v": round(best[1] / self.H, 6)}
        keep = [ln for ln in links
                if abs(_wrap_dx(out_terms[ln["a"]]["u"] * self.W, out_terms[ln["b"]]["u"] * self.W)) <= SIM_EDGE_MAX_DU * self.W]
        return {"terms": out_terms,
                "themes": {k: {"u": round(x / self.W, 6), "v": round(y / self.H, 6)} for k, (x, y) in th_pos.items()},
                "links": keep,
                "term_theme": {tid: name_of[theme_of[tid]] for tid in ids if tid in theme_of}}

    def overlaps(self, res: dict, terms: List[dict], themes: List[dict], group_us: List[float]) -> dict:
        """Acceptance counters on a layout result: labels on a poster, labels over a theme
        label, labels split over a wall edge, term-term overlaps."""
        size = {t["id"]: label_half(t.get("label", ""), term_font_px(t.get("weight", 1))) for t in terms}
        tsize = {th["id"]: label_half(th.get("name", ""), THEME_FONT_PX) for th in themes}
        posters = [(x, y, hw - POSTER_PAD_PX, hh - POSTER_PAD_PX) for x, y, hw, hh in self.poster_boxes(group_us)]

        def hit(a, b):
            return (abs(_wrap_dx(a[0], b[0])) < a[2] + b[2]) and abs(a[1] - b[1]) < a[3] + b[3]

        boxes = {tid: (p["u"] * self.W, p["v"] * self.H, *size[tid]) for tid, p in res["terms"].items()}
        tboxes = {k: (p["u"] * self.W, p["v"] * self.H, *tsize[k]) for k, p in res["themes"].items()}
        allb = list(boxes.values()) + list(tboxes.values())
        on_poster = sum(1 for b in allb if any(hit(b, p) for p in posters))
        over_theme = sum(1 for b in boxes.values() if any(hit(b, t) for t in tboxes.values()))
        split = sum(1 for (x, _y, hw, _hh) in allb
                    if x - hw < 0 or x + hw > self.W or any(x - hw < s < x + hw for s in self.separators))
        ids = list(boxes)
        term_overlap = sum(1 for i in range(len(ids)) for j in range(i + 1, len(ids))
                           if hit(boxes[ids[i]], boxes[ids[j]]))
        return {"on_poster": on_poster, "over_theme": over_theme, "split": split, "term_overlap": term_overlap}
