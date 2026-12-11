# tools/parity/report.py
"""Reports of a parity diff (design section 9). The public report carries structure only; the
private one (side-by-side images, raw values) is written only when asked for."""
from __future__ import annotations

import json
import re
from pathlib import Path

from tools.parity.vocab import IDENT, UNEXPRESSIBLE

SCHEMA = "parity-report/1"
_ID = re.compile(r"^M-[a-z]+(-[a-z0-9]+)+$|^ev\.[a-z_.:]+(@(s2c|c2s|poll))?$")


class UnsafeReport(Exception):
    pass


def _vocab_values(doc: dict) -> set[str]:
    vals: set[str] = {UNEXPRESSIBLE, "present", "absent", "ok", "unsupported", "failed"}
    for f in doc["facts"].values():
        vals.update(v for v in f.get("values", []) if isinstance(v, str))
    for e in doc["events"].values():
        for k, v in e.items():
            if isinstance(v, list):
                vals.update(x for x in v if isinstance(x, str))
    return vals


def _safe(value, vocab: set[str]) -> bool:
    if value is None or isinstance(value, (bool, int, float)):
        return True
    if isinstance(value, list):
        return all(_safe(v, vocab) for v in value)
    if isinstance(value, str):
        return value in vocab or bool(_ID.match(value)) or (value.startswith("sha8:") and bool(IDENT.match(value)))
    return False


def assert_public_safe(rows: list[dict], doc: dict) -> None:
    vocab = _vocab_values(doc)
    for r in rows:
        for key in ("original", "port"):
            if not _safe(r.get(key), vocab):
                raise UnsafeReport(f"{r['key']}: {key} value is not structure-only")


def _cell(v) -> str:
    if isinstance(v, list):
        return ", ".join(f"`{x}`" for x in v) or "-"
    return "-" if v is None else f"`{v}`"


def write(out: Path, rows: list[dict], failed: set[str], doc: dict, *, private: Path | None = None,
          base_dirs=None) -> str:
    assert_public_safe(rows, doc)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    info = [r for r in rows if r["class"] == "pixel-info"]
    accepted = [r for r in rows if r["class"] != "pixel-info" and r.get("accepted")]
    unaccepted = [r for r in rows if r["class"] != "pixel-info" and not r.get("accepted")]
    summary = f"diff: {len(rows)} rows, {len(accepted)} accepted, {len(unaccepted)} unaccepted, {len(info)} info"
    (out / "report.json").write_text(json.dumps({"schema": SCHEMA, "summary": summary, "failed_rules": sorted(failed),
                                                 "rows": rows}, indent=1, sort_keys=True), encoding="utf-8")
    md = ["# Parity diff report", "", summary, ""]
    if failed:
        md += [f"Failed acceptance rules: {', '.join(sorted(failed))}", ""]
    for scen in sorted({r["scenario"] for r in rows}):
        md += [f"## {scen}", "", "| step | surface | variant | class | what | original | port | accepted |",
               "|---|---|---|---|---|---|---|---|"]
        for r in [x for x in rows if x["scenario"] == scen]:
            md.append(f"| {r['step']} | {r['surface']} | {r['variant']} | {r['class']} | `{r['what']}` | "
                      f"{_cell(r['original'])} | {_cell(r['port'])} | {r.get('accepted') or '-'} |")
        md.append("")
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")
    if private is not None:
        _write_private(Path(private), rows, base_dirs)
    return summary


def _write_private(dest: Path, rows: list[dict], base_dirs) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "report-full.json").write_text(json.dumps(rows, indent=1, sort_keys=True), encoding="utf-8")
    if not base_dirs:
        return
    from PIL import Image
    for r in rows:
        if r["class"] != "pixel-info":
            continue
        rel = Path("png") / r["scenario"]
        hits = [sorted((d / rel).glob(f"*-{r['step']}/{r['surface']}__{r['variant']}.png")) for d in base_dirs]
        if not all(hits):
            continue
        a, b = Image.open(hits[0][0]), Image.open(hits[1][0])
        sheet = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), "white")
        sheet.paste(a, (0, 0))
        sheet.paste(b, (a.width, 0))
        target = dest / "side-by-side" / r["scenario"] / r["step"] / f"{r['surface']}__{r['variant']}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(target)
