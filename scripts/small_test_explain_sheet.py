"""Sheet for "explained" coverage in the small test (docs/small_test.md, "Rescore").

For every failed dish (dish_ok=no in labels/small_test_outcomes.csv), one row per condition of the fold where that
recording is held out (fold 1: half 2, fold 2: half 1), with the pooled cid, condition text, when and good_enough,
but no method and no judgment. The judge fills `explains` (yes / no) and `note`: would this condition being not
met account for the recorded failure reason (all of it or a clear part of it)? The judge sees no frames and no
met/not_met judgments, so the answer doesn't depend on whether the condition was broken.

Writes labels/small_test_explains.csv; refuses to overwrite it.

  python scripts/small_test_explain_sheet.py
"""
import csv
import sys
from pathlib import Path

OUT = Path("labels/small_test_explains.csv")


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists; never overwritten")
    split = {r["recording_id"]: r["half"] for r in csv.DictReader(open("labels/small_test_split.csv"))}
    rows = []
    for o in csv.DictReader(open("labels/small_test_outcomes.csv")):
        if o["dish_ok"] != "no":
            continue
        fold = 1 if split[o["recording_id"]] == "2" else 2
        key = [k for k in csv.DictReader(open(f"labels/small_test_condition_key_fold{fold}.csv"))
               if k["recipe"] == o["recipe"]]
        for k in sorted(key, key=lambda k: k["cid"]):
            rows.append({"recording_id": o["recording_id"], "recipe": o["recipe"], "fold": fold,
                         "failure_reason": o["reason"], "cid": k["cid"], "condition": k["condition"],
                         "when": k["when"], "good_enough": k["good_enough"], "explains": "", "note": "",
                         "status": ""})
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{OUT}: {len(rows)} rows, {len({r['recording_id'] for r in rows})} failed dishes")


if __name__ == "__main__":
    main()
