"""Fill the `severity` column of labels/mistake_tags.csv from the three evidence columns (rule in CLAUDE.md).

critical: result_affected=yes or safety_issue=yes; minor: only later_trouble=yes; harmless: all three no.
cant_tell counts as no, and any cant_tell sets unsure=1 (unsure is never cleared here, since it also covers Q1).
Rerun after editing the evidence columns. Rows with an empty evidence column are left with an empty severity.

  python scripts/derive_severity.py            # rewrites labels/mistake_tags.csv in place
  python scripts/derive_severity.py --check    # only reports rows whose severity is out of date
"""
import argparse, csv, sys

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
        unsure = "1" if any(r[k].strip() == "cant_tell" for k in EVIDENCE) else r["unsure"]
        if (s, unsure) != (r["severity"], r["unsure"]):
            stale += 1
            print(f"row {n:2d} {r['clip']}: severity {r['severity'] or '-'} -> {s or '-'}, unsure {r['unsure']} -> {unsure}")
            r["severity"], r["unsure"] = s, unsure
    if args.check:
        sys.exit(1 if stale else 0)
    with open(args.tags, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    counts = {}
    for r in rows:
        counts[r["severity"] or "-"] = counts.get(r["severity"] or "-", 0) + 1
    print(f"{stale} rows updated; severity counts: {counts}")


if __name__ == "__main__":
    main()
