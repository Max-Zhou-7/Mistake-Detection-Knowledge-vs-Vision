"""Check labels/mistake_tags.csv against the rules in CLAUDE.md ("Mistake labels"), and recompute rule_first_level.

Checks:
  - every column with a fixed set of values holds an allowed value;
  - the columns agree with each other (context and required_context only for seen_with_context,
    required_measurement only for not_seen, required_rule=none exactly when what_should_happen=obvious, ...);
  - each required_rule appears word for word in knowledge/{task}.yaml, as one line of a level without its list
    number or bullet (a line wrapped over several yaml lines counts as one line; whitespace is normalized);
  - rule_first_level is the lowest level whose text has that line (levels are cumulative);
  - severity and has_cant_tell match derive_severity.py; interacts_with names rows of the same recording, both ways.

  python scripts/validate_tags.py               # report only; exit 1 if anything is wrong
  python scripts/validate_tags.py --fix-levels  # also rewrite rule_first_level where it differs
"""
import argparse, csv, re, sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from derive_severity import EVIDENCE, severity  # noqa: E402

ALLOWED = {
    "what_happened": {"seen", "seen_with_context", "not_seen"},
    "context": {"", "label", "container", "earlier_frame", "other"},
    "what_should_happen": {"obvious", "needs_rule"},
    "rule_first_level": {"3", "4", "5", "none"},
    "result_affected": {"yes", "no", "cant_tell"},
    "later_trouble": {"yes", "no", "cant_tell"},
    "safety_issue": {"yes", "no", "cant_tell"},
    "severity": {"critical", "minor", "harmless"},
    "potential_severity": {"critical", "minor", "harmless", "cant_tell"},
    "unsure_label": {"0", "1"},
    "has_cant_tell": {"0", "1"},
    "status": {"proposed", "core_checked", "checked"},
}
ITEM = re.compile(r"^\s*(?:\d+\.\s+|-\s+)")  # list number "3. " or bullet "- "


def norm(s):
    return " ".join(s.split())


def level_lines(text):
    """The lines of one level: list items (with their wrapped continuation lines joined) and plain lines."""
    out, cur = [], None
    for raw in text.splitlines():
        if not raw.strip():
            cur = None
            continue
        if ITEM.match(raw):
            cur = [ITEM.sub("", raw)]
            out.append(cur)
        elif cur is not None and raw[:1].isspace():  # continuation of a wrapped list item (indented under it)
            cur.append(raw)
        else:
            cur = [raw]
            out.append(cur)
    return [norm(" ".join(x)) for x in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", default="labels/mistake_tags.csv")
    ap.add_argument("--knowledge", default="knowledge/pinwheels.yaml")
    ap.add_argument("--fix-levels", action="store_true")
    args = ap.parse_args()

    k = yaml.safe_load(open(args.knowledge))
    lines = {lv: set(level_lines(k.get(f"level{lv}") or "")) for lv in range(1, 6)}
    with open(args.tags, newline="") as fh:
        reader = csv.DictReader(fh)
        fields, rows = reader.fieldnames, list(reader)

    problems, fixed = [], []

    def bad(n, msg):
        problems.append(f"row {n:2d} {rows[n - 1]['clip']}: {msg}")

    for n, r in enumerate(rows, 1):
        for col, ok in ALLOWED.items():
            if col in r and r[col] not in ok:
                bad(n, f"{col}={r[col]!r} not in {sorted(ok)}")
        wh, wsh, rule = r["what_happened"], r["what_should_happen"], r["required_rule"].strip()
        if (wh == "seen_with_context") != (r["context"] != ""):
            bad(n, f"context={r['context']!r} must be set exactly when what_happened=seen_with_context")
        if (wh == "seen_with_context") != (r["required_context"] != "none"):
            bad(n, "required_context must be filled exactly when what_happened=seen_with_context")
        if (wh == "not_seen") != (r["required_measurement"] != "none"):
            bad(n, "required_measurement must be filled exactly when what_happened=not_seen")
        if (wsh == "obvious") != (rule == "none"):
            bad(n, f"required_rule={rule!r} must be 'none' exactly when what_should_happen=obvious")
        # word-for-word check and the recomputed level
        if rule in ("none", "not_in_levels"):
            want = "none"
        else:
            found = [lv for lv in range(1, 6) if norm(rule) in lines[lv]]
            if not found:
                bad(n, f"required_rule not found word for word in {args.knowledge}: {rule!r}")
                want = r["rule_first_level"]
            else:
                want = str(min(found))
        if want != r["rule_first_level"]:
            if args.fix_levels:
                fixed.append(f"row {n:2d} {r['clip']}: rule_first_level {r['rule_first_level']} -> {want}")
                r["rule_first_level"] = want
            else:
                bad(n, f"rule_first_level={r['rule_first_level']} but the rule first appears at level {want}")
        # derived columns
        if r["severity"] != severity(r):
            bad(n, f"severity={r['severity']} but the evidence gives {severity(r)} (run derive_severity.py)")
        ct = "1" if any(r[c] == "cant_tell" for c in EVIDENCE) else "0"
        if r["has_cant_tell"] != ct:
            bad(n, f"has_cant_tell={r['has_cant_tell']} but should be {ct} (run derive_severity.py)")
        for b in filter(None, r["interacts_with"].split(";")):
            if not b.isdigit() or not 1 <= int(b) <= len(rows) or int(b) == n:
                bad(n, f"interacts_with names {b!r}, not another row")
                continue
            o = rows[int(b) - 1]
            if o["video_id"] != r["video_id"]:
                bad(n, f"interacts_with row {b} is from recording {o['video_id']}, not {r['video_id']}")
            if str(n) not in o["interacts_with"].split(";"):
                bad(n, f"interacts_with row {b}, but row {b} doesn't list row {n}")

    for f in fixed:
        print(f)
    if args.fix_levels and fixed:
        with open(args.tags, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    for p in problems:
        print(p)
    print(f"{len(rows)} rows: {len(problems)} problems, {len(fixed)} rule_first_level values rewritten")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
