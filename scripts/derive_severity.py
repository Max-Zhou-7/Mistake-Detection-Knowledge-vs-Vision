"""Fill the `severity` column of labels/mistake_tags.csv from the three evidence columns (rule in CLAUDE.md).

critical: result_affected=yes or safety_issue=yes; minor: only later_trouble=yes; harmless: all three no.
cant_tell counts as no. has_cant_tell is derived here: 1 if any evidence column is cant_tell, else 0. unsure_label
(doubt about the Q1 label, set by hand) is never touched here.
A severity is "sure" if resolving its cant_tell values either way can't change it (is_sure), else "from cant_tell".
Rerun after editing the evidence columns. Rows with an empty evidence column are left with an empty severity.

  python scripts/derive_severity.py            # rewrites labels/mistake_tags.csv in place
  python scripts/derive_severity.py --check    # only reports rows whose severity is out of date
"""
import argparse, csv, itertools, sys

EVIDENCE = ["result_affected", "later_trouble", "safety_issue"]
VALUES = {"yes", "no", "cant_tell"}


def severity(row):
    v = {k: row[k].strip() for k in EVIDENCE}
    if any(x == "" for x in v.values()):
        return ""
    bad = [k for k, x in v.items() if x not in VALUES]
    if bad:
        sys.exit(f"{row['clip']}: {bad} must be yes / no / cant_tell, got {[v[k] for k in bad]}")
    if v["result_affected"] == "yes" or v["safety_issue"] == "yes":
        return "critical"
    if v["later_trouble"] == "yes":
        return "minor"
    return "harmless"


def is_sure(row):
    """True if every way of resolving the cant_tell values (each to yes or no) gives the same severity."""
    ct = [k for k in EVIDENCE if row[k].strip() == "cant_tell"]
    outcomes = {severity({**row, **dict(zip(ct, vals))}) for vals in itertools.product(("yes", "no"), repeat=len(ct))}
    return len(outcomes) == 1


def summary(rows):
    """Severity counts, each split into sure (is_sure) and from cant_tell (resolving a cant_tell could change it)."""
    out = []
    for sev in ("critical", "minor", "harmless", ""):
        rs = [r for r in rows if r["severity"] == sev]
        if not rs:
            continue
        changeable = sum(sev != "" and not is_sure(r) for r in rs)
        out.append(f"{sev or '(no evidence)'}: {len(rs)}  ({sev or '-'} (sure) {len(rs) - changeable}, "
                   f"{sev or '-'} (from cant_tell) {changeable})")
    return "severity counts:\n  " + "\n  ".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", default="labels/mistake_tags.csv")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    with open(args.tags, newline="") as fh:
        reader = csv.DictReader(fh)
        fields, rows = reader.fieldnames, list(reader)
    stale = 0
    for n, r in enumerate(rows, 1):
        s = severity(r)
        ct = "1" if any(r[k].strip() == "cant_tell" for k in EVIDENCE) else "0"
        if (s, ct) != (r["severity"], r["has_cant_tell"]):
            stale += 1
            print(f"row {n:2d} {r['clip']}: severity {r['severity'] or '-'} -> {s or '-'}, "
                  f"has_cant_tell {r['has_cant_tell'] or '-'} -> {ct}")
            r["severity"], r["has_cant_tell"] = s, ct
    if args.check:
        sys.exit(1 if stale else 0)
    with open(args.tags, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{stale} rows updated")
    print(summary(rows))


if __name__ == "__main__":
    main()
