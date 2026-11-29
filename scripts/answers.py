"""Parse the model's two-line answer. Shared by run_vlm.py and evaluate.py (no dependencies)."""
import re


def parse(answer):
    """Return (label, what, format_ok).

    label: "YES" / "NO" / None. Takes "MISTAKE: YES|NO" if present; otherwise accepts a first line that is
    just YES or NO (the model sometimes drops the labels, e.g. "NO\\nnone").
    format_ok: True only if both "MISTAKE:" and "WHAT:" lines are present.
    """
    m = re.search(r"MISTAKE:\s*(YES|NO)\b", answer, re.I)
    w = re.search(r"WHAT:\s*(.*)", answer, re.I)
    lines = [l.strip() for l in answer.strip().splitlines() if l.strip()]
    label = m.group(1).upper() if m else None
    what = w.group(1).strip() if w else None
    if label is None and lines and re.fullmatch(r"(YES|NO)[.!]?", lines[0], re.I):
        label = lines[0].rstrip(".!").upper()
        what = lines[1] if len(lines) > 1 else None
    return label, what, bool(m and w)
