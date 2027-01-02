# CoThinker — plugins/interview_round/seats.py: seat ring, start seats, the `seats` payload
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Who sits where at one table, as far as the interview needs it.

Pure functions, no I/O. Seats are 1-based and form a ring of `ring_size`.

* `next_connected_seat` and `asker_seat` walk the ring over the seats that
  have a phone right now: the answerer is the next connected seat, the asker
  the connected seat right before the answerer.
* `spread_start_seats` gives every table its start seat so that, with more
  tables than roles, the tables that must share a role start as far apart in
  the room as possible. Table positions (metres on the floor) are passed in;
  a table without a position starts at seat 1. Algorithm: of all ways to pick
  k disjoint table pairs (k = tables - roles), take the one whose smallest
  pair distance is largest (tie: larger distance sum); pair 1 -> seat 1,
  pair 2 -> seat 2, ..., then the single tables in table order get the
  remaining seats.
* `seats_payload` assembles the `seats` intent: connected seats, each seat's
  object and icon, the seat that starts next, the roles' given names and
  which seats ever logged in.
"""
from __future__ import annotations

import itertools
import math
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

Point = Tuple[float, float]


def next_connected_seat(after: int, connected: Iterable[int], ring_size: int) -> Optional[int]:
    """The next seat strictly after `after` (1-based, wraps past `ring_size`)
    that is in `connected`. Empty seats are skipped, and a seat that connects
    later slots in at its own position, since this is recomputed every time.
    None if nobody is connected."""
    connected = set(connected)
    if not connected or ring_size <= 0:
        return None
    for step in range(1, ring_size + 1):
        candidate = ((after - 1 + step) % ring_size) + 1
        if candidate in connected:
            return candidate
    return None


def asker_seat(answer_seat: Optional[int], connected: Iterable[int], ring_size: int) -> Optional[int]:
    """The asker = the CONNECTED seat right before the answerer (ring order),
    never the answerer itself; None with only one phone at the table. Read
    live, so an asker who drops mid-turn hands the cards to the next one."""
    if answer_seat is None or ring_size <= 0:
        return None
    connected = set(connected)
    for back in range(1, ring_size):
        seat = ((answer_seat - 1 - back) % ring_size) + 1
        if seat in connected:
            return seat
    return None


def best_pairs(points: Mapping[str, Point], k: int) -> List[Tuple[str, str]]:
    """The k disjoint pairs maximising the minimum pair distance, tie -> larger
    sum (then the first found in table order, deterministic). Brute force: 8
    tables, k=3 is 420 pair sets."""
    names = sorted(points)
    if k <= 0 or len(names) < 2:
        return []
    k = min(k, len(names) // 2)
    dist = {(a, b): math.dist(points[a], points[b]) for a, b in itertools.combinations(names, 2)}
    best_key, best = None, []
    for pairs in itertools.combinations(sorted(dist), k):
        flat = [x for p in pairs for x in p]
        if len(set(flat)) != len(flat):
            continue
        ds = [dist[p] for p in pairs]
        key = (round(min(ds), 9), round(sum(ds), 9))
        if best_key is None or key > best_key:
            best_key, best = key, list(pairs)
    # pair order: farthest first, so seat 1 goes to the most distant pair
    return sorted(best, key=lambda p: (-round(dist[p], 9), p))


def _points(tables: Sequence[str], positions: Mapping[str, Optional[Point]]) -> Dict[str, Point]:
    return {nn: tuple(positions[nn]) for nn in tables if positions.get(nn) is not None}


def spread_start_seats(tables: Iterable[str], n_roles: int,
                       positions: Mapping[str, Optional[Point]]) -> Dict[str, int]:
    """{table: start seat} for every table in `tables`. Tables without a
    position start at seat 1. More tables than 2 * n_roles wrap around (seat
    numbers modulo n_roles)."""
    tables = list(dict.fromkeys(tables))
    if n_roles <= 0:
        return {nn: 1 for nn in tables}
    points = _points(tables, positions)
    pairs = best_pairs(points, len(points) - n_roles)
    out: Dict[str, int] = {}
    seat = 0
    for a, b in pairs:
        seat += 1
        out[a] = out[b] = ((seat - 1) % n_roles) + 1
    for nn in sorted(points):
        if nn not in out:
            seat += 1
            out[nn] = ((seat - 1) % n_roles) + 1
    for nn in tables:
        out.setdefault(nn, 1)
    return {nn: out[nn] for nn in tables}


def describe(tables: Sequence[str], seats: Mapping[str, int],
             positions: Mapping[str, Optional[Point]]) -> str:
    """One log line: '01=1,02=3,...' plus the shared pairs with their distances."""
    points = _points(tables, positions)
    by_seat: Dict[int, List[str]] = {}
    for nn in tables:
        by_seat.setdefault(seats[nn], []).append(nn)
    shared = []
    for seat, nns in sorted(by_seat.items()):
        if len(nns) == 2 and all(n in points for n in nns):
            shared.append(f"{nns[0]}<->{nns[1]} {math.dist(points[nns[0]], points[nns[1]]):.1f}m")
    return ",".join(f"{nn}={seats[nn]}" for nn in tables) + (f" shared: {'; '.join(shared)}" if shared else "")


def _padded_strings(values: Sequence[object], n: int) -> List[str]:
    out = [str(v) if isinstance(v, str) else "" for v in list(values)[:n]]
    return out + [""] * (n - len(out))


def seats_payload(connected: Iterable[int], ring_size: int, objects: Sequence[object],
                  icons: Sequence[object], names: Sequence[object], start_seat: Optional[int],
                  ever_logged_in: Iterable[int]) -> dict:
    """The `seats` intent payload. `objects[i]`, `icons[i]` and `names[i]`
    belong to seat `i + 1`; every list has exactly `ring_size` entries."""
    ever = set(ever_logged_in)
    return {"connected": sorted(set(connected)), "ring_size": ring_size,
            "objects": _padded_strings(objects, ring_size),
            "icons": _padded_strings(icons, ring_size),
            "start_seat": start_seat,
            "names": _padded_strings(names, ring_size),
            "ever_logged_in": [seat in ever for seat in range(1, ring_size + 1)]}
