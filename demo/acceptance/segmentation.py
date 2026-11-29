# demo/acceptance/segmentation.py
"""Segmentation metric (ADR 0025 rule 4, spec E6/E7). WER and alignment come
from jiwer; sentence-boundary P/R/F1 is counted here because no maintained
package scores boundaries between two differently-worded texts (NLTK's
pk/windowdiff need identical token sequences).

`python -m demo.acceptance.segmentation --check RUNS.jsonl --config eou=0.5
[--baseline demo/acceptance/baseline.yaml]`: reads the rows of `RUNS.jsonl`
(one JSON object per line, written by `demo.acceptance.seg_run`, each with a
`config` field) whose `config` matches `--config`, and reports one
`segmentation.<config>.<metric>` row per metric in `CHECK_METRICS` --
`FAIL` if the worst of the matching rows exceeds the `baseline:
segmentation.<metric>` bound, else `PASS`. Exits 1 on any FAIL, 2 (with no
rows printed) when `--check` names no row for `--config`."""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

import jiwer
import yaml

from .report import Check

SENT_END = (".", "!", "?", "…")
LOWER_IS_BETTER = ("wer", "boundary_error", "share_no_sentence_end", "share_short")
CHECK_METRICS = ("wer", "boundary_error", "share_short")
DEFAULT_BASELINE = Path(__file__).resolve().parent / "baseline.yaml"


class NotSeparated(ValueError):
    pass


def _words(text: str) -> list:
    return re.sub(r"[^\w\s]", " ", text.lower()).split()


def _ends_sentence(text: str) -> bool:
    # Strip trailing closing quotes/brackets, then look for sentence punctuation.
    return text.rstrip().rstrip("\"'“”‘’»«)]").endswith(SENT_END)


def share_no_sentence_end(lines) -> float:
    lines = [ln.strip() for ln in lines if ln and ln.strip()]
    return sum(not _ends_sentence(ln) for ln in lines) / len(lines) if lines else 1.0


def fragmentation(lines) -> dict:
    lines = [ln.strip() for ln in lines if ln and ln.strip()]
    lens = [len(ln) for ln in lines] or [0]
    return {"n": len(lines), "median_chars": statistics.median(lens),
            "share_no_sentence_end": share_no_sentence_end(lines),
            "share_short": sum(n < 15 for n in lens) / len(lines) if lines else 1.0}


def _cuts(units) -> list:
    out, n = [], 0
    for u in units:
        n += len(_words(u))
        out.append(n)
    return out[:-1]


def _hyp_to_ref(ref_words, hyp_words) -> list:
    m = [0] * len(hyp_words)
    out = jiwer.process_words(" ".join(ref_words), " ".join(hyp_words))
    for ch in out.alignments[0]:
        for k in range(ch.hyp_start_idx, ch.hyp_end_idx):
            if ch.type in ("equal", "substitute"):
                m[k] = ch.ref_start_idx + (k - ch.hyp_start_idx)
            else:
                m[k] = max(ch.ref_start_idx - 1, 0)
    return m


def boundaries(ref_sentences, hyp_lines, tol: int = 1) -> dict:
    ref_words = _words(" ".join(ref_sentences))
    hyp_words = _words(" ".join(hyp_lines))
    ref_b = _cuts(ref_sentences)
    if not hyp_words or not ref_words:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "boundary_error": 1.0}
    m = _hyp_to_ref(ref_words, hyp_words)
    hyp_b = [m[b - 1] + 1 for b in _cuts(hyp_lines) if b > 0]
    used, hits = set(), 0
    for h in hyp_b:
        for r in ref_b:
            if r not in used and abs(h - r) <= tol:
                used.add(r)
                hits += 1
                break
    p = hits / len(hyp_b) if hyp_b else (1.0 if not ref_b else 0.0)
    r = hits / len(ref_b) if ref_b else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1, "boundary_error": 1 - f1}


def wer(ref_sentences, hyp_lines) -> float:
    return jiwer.wer(" ".join(_words(" ".join(ref_sentences))), " ".join(_words(" ".join(hyp_lines))))


def score_clip(ref_text: str, hyp_lines) -> dict:
    ref = [ln for ln in ref_text.splitlines() if ln.strip()]
    return {"wer": wer(ref, hyp_lines), **boundaries(ref, hyp_lines), **fragmentation(hyp_lines)}


def derive_bounds(runs, chosen, pre_fix, metrics=LOWER_IS_BETTER) -> dict:
    """Spec E7: bound = max over the chosen config's repeats + max(spread, 0.02).
    Valid only if the pre-fix config exceeds at least one bound."""
    bounds = {}
    for m in metrics:
        vals = [r[m] for r in runs[chosen]]
        bounds[m] = max(vals) + max(max(vals) - min(vals), 0.02)
    if not any(max(r[m] for r in runs[pre_fix]) > bounds[m] for m in metrics):
        raise NotSeparated(f"{pre_fix} stays within every bound of {chosen}")
    return bounds


# --------------------------------------------------------------- --check CLI

def load_rows(path, config: str) -> list:
    """JSONL rows (one `demo.acceptance.seg_run` run each) whose `config`
    field equals `config`."""
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        if row.get("config") == config:
            rows.append(row)
    return rows


def baseline_bound(data: dict, metric: str):
    """-> float value of `thresholds: segmentation.<metric>` in a loaded
    baseline.yaml, or None when absent or malformed."""
    entry = (data.get("thresholds") or {}).get(f"segmentation.{metric}")
    if not isinstance(entry, dict) or not isinstance(entry.get("value"), (int, float)):
        return None
    return float(entry["value"])


def check_rows(rows: list, config: str, bounds: dict) -> list:
    """One `segmentation.<config>.<metric>` Check per `CHECK_METRICS`: FAIL
    if the worst (highest) of `rows`' values for that metric exceeds
    `bounds[metric]`, else PASS. FAIL (not SKIPPED) when a bound or a row's
    value is missing -- an un-checkable metric must not read as a pass."""
    out = []
    for metric in CHECK_METRICS:
        cid = f"segmentation.{config}.{metric}"
        bound = bounds.get(metric)
        if bound is None:
            out.append(Check(cid, "FAIL", f"no baseline:segmentation.{metric} bound"))
            continue
        values = [r[metric] for r in rows if metric in r]
        if not values:
            out.append(Check(cid, "FAIL", f"no {metric!r} value for config={config!r}"))
            continue
        worst = max(values)
        out.append(Check(cid, "PASS" if worst <= bound else "FAIL",
                         f"{worst:.4f} {'<=' if worst <= bound else '>'} bound {bound}"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", required=True, help="JSONL of seg_run.py rows")
    ap.add_argument("--config", required=True, help='e.g. "eou=0.5"')
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    a = ap.parse_args(argv)

    data = yaml.safe_load(Path(a.baseline).read_text(encoding="utf-8")) or {}
    bounds = {m: baseline_bound(data, m) for m in CHECK_METRICS}
    rows = load_rows(a.check, a.config)
    if not rows:
        print(f"FAIL segmentation.{a.config}: no rows for config={a.config!r} "
              f"in {a.check}")
        return 1
    checks = check_rows(rows, a.config, bounds)
    for c in checks:
        print(f"{c.status} {c.id}: {c.evidence}")
    return 1 if any(c.status == "FAIL" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
