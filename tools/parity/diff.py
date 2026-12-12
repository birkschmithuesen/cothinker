# tools/parity/diff.py
"""Behaviour diff between two snapshots in the matrix vocabulary (design section 8)."""
from __future__ import annotations

import fnmatch
import json
import tomllib
from pathlib import Path

from tools.parity.normalise import events_for_diff, view_key
from tools.parity.vocab import UNEXPRESSIBLE

ACCEPTED = Path(__file__).resolve().parents[2] / "docs" / "parity" / "accepted.toml"
INFO = {"pixel-info"}
AGAINST = ("baseline", "original")


def read_snapshot(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def _row(cls, scenario, step, surface, variant, what, original, port) -> dict:
    return {"key": f"{scenario}/{step}/{surface}/{variant}/{cls}/{what}", "class": cls, "scenario": scenario,
            "step": step, "surface": surface, "variant": variant, "what": what,
            "original": original, "port": port}


def diff(orig: list[dict], port: list[dict], doc: dict, *, surfaces: set[str] | None = None,
         base_dirs: tuple[Path, Path] | None = None) -> list[dict]:
    out: list[dict] = []
    so = {(r["scenario"], r["step"]): r for r in orig if r["kind"] == "step"}
    sp = {(r["scenario"], r["step"]): r for r in port if r["kind"] == "step"}
    for k in sorted(set(so) | set(sp)):
        a, b = so.get(k), sp.get(k)
        if a is None or b is None:
            out.append(_row("step-missing", k[0], k[1], "-", "-", "step", a is not None, b is not None))
        elif a["status"] != b["status"]:
            out.append(_row("step-status", k[0], k[1], "-", "-", "status", a["status"], b["status"]))
    vo = {view_key(r): r for r in orig if r["kind"] == "view" and (not surfaces or r["surface"] in surfaces)}
    vp = {view_key(r): r for r in port if r["kind"] == "view" and (not surfaces or r["surface"] in surfaces)}
    for k in sorted(set(vo) | set(vp)):
        a, b = vo.get(k), vp.get(k)
        if a is None or b is None:
            out.append(_row("view-missing", *k, "view", a is not None, b is not None))
            continue
        for name in sorted(set(a["facts"]) | set(b["facts"])):
            x, y = a["facts"].get(name, UNEXPRESSIBLE), b["facts"].get(name, UNEXPRESSIBLE)
            if x == y:
                continue
            cls = "fact-unexpressible" if UNEXPRESSIBLE in (x, y) else "fact-differs"
            out.append(_row(cls, *k, name, x, y))
        ea, eb = events_for_diff(a["events"], doc), events_for_diff(b["events"], doc)
        for ev in sorted(set(ea) | set(eb)):
            x, y = ea.get(ev), eb.get(ev)
            if x == y:
                continue
            what = f"{ev[0]}@{ev[1]}"
            if x is None:
                out.append(_row("event-extra", *k, what, None, y))
            elif y is None:
                out.append(_row("event-missing", *k, what, x, None))
            else:
                out.append(_row("event-extra" if y > x else "event-missing", *k, what, x, y))
        if sorted(a["rows"]) != sorted(b["rows"]):
            out.append(_row("row-differs", *k, "rows", sorted(a["rows"]), sorted(b["rows"])))
        if not (a["settle_ok"] and b["settle_ok"]):
            out.append(_row("settle-failed", *k, "settle", a["settle_ok"], b["settle_ok"]))
        if base_dirs and a.get("png") and b.get("png") and a.get("png_size") == b.get("png_size"):
            pa, pb = base_dirs[0] / a["png"], base_dirs[1] / b["png"]
            if pa.is_file() and pb.is_file():   # a promoted baseline carries no images
                from tools.design_gate.reference_diff import diff_images
                r = diff_images(pa, pb)
                out.append(_row("pixel-info", *k, "pixels", None, round(r.ratio, 4)))
    return out


def load_accepted(path: Path = ACCEPTED) -> list[dict]:
    if not Path(path).exists():
        return []
    return list(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("accepted", []))


def _matches(pattern: str, key: str) -> bool:
    pp, kp = pattern.split("/"), key.split("/")
    if len(pp) != len(kp):
        return False
    return all(p == k or (i == 3 and fnmatch.fnmatchcase(k, p)) for i, (p, k) in enumerate(zip(pp, kp)))


def apply_accepted(rows: list[dict], accepted: list[dict], *, full: bool,
                   against: str = "baseline") -> tuple[list[dict], set[str]]:
    failed: set[str] = set()
    if any(a.get("against") not in AGAINST for a in accepted):
        failed.add("A-against")
    accepted = [a for a in accepted if a.get("against") == against]
    if any(not str(a.get("issue", "")).strip() for a in accepted):
        failed.add("A-reviewed")
    used = set()
    out = []
    for r in rows:
        hit = next((i for i, a in enumerate(accepted) if _matches(a["key"], r["key"])), None)
        if hit is not None:
            used.add(hit)
        out.append({**r, "accepted": accepted[hit].get("issue") if hit is not None else None})
    if full and any(i not in used for i in range(len(accepted))):
        failed.add("A-stale")
    return out, failed
