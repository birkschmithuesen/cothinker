# demo/acceptance/segmentation.py
"""Segmentation metric (ADR 0025 rule 4, spec E6/E7). WER and alignment come
from jiwer; sentence-boundary P/R/F1 is counted here because no maintained
package scores boundaries between two differently-worded texts (NLTK's
pk/windowdiff need identical token sequences)."""
from __future__ import annotations

import re
import statistics

import jiwer

SENT_END = (".", "!", "?", "…")
LOWER_IS_BETTER = ("wer", "boundary_error", "share_no_sentence_end", "share_short")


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
