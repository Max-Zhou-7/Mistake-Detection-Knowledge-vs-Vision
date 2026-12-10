"""Scores for the two-fold small test (docs/small_test.md, "Two-fold version").

Reads labels/small_test_judgments_fold{1,2}.csv (resolved_judgment), labels/small_test_condition_key_fold{1,2}.csv
(cid -> method) and labels/small_test_outcomes.csv (normal, dish_ok). Per method (A, B) and recipe, pooled over both
folds (each recording is judged once, in the fold where it is held out):
- necessity: normal recordings that meet every condition of the method's list;
- coverage: dish_ok=no recordings that break at least one condition; dish_ok=cant_tell is left out and listed;
- length: conditions per list (A once; B per fold);
- secondary: erroneous recordings with dish_ok=yes that break a condition.
`uncertain` gives a range: the score with uncertain counted as met (first) and as not met (second). Each recording
is named with the conditions it breaks (original ids; u = uncertain). Refuses to run on an unfilled sheet.

  python scripts/score_small_test.py > docs/small_test_results_raw.md
"""
import csv
import sys
from collections import defaultdict

RECIPES = ["microwaveeggsandwich", "sautedmushrooms"]


def main():
    out = {r["recording_id"]: r for r in csv.DictReader(open("labels/small_test_outcomes.csv"))}
    broken = defaultdict(lambda: {"not_met": [], "uncertain": []})  # (method, recording) -> condition ids
    length = defaultdict(int)  # (method, recipe, fold)
    recs = {}  # recording -> recipe
    for f in (1, 2):
        key = {(k["recipe"], k["cid"]): k for k in csv.DictReader(open(f"labels/small_test_condition_key_fold{f}.csv"))}
        for k in key.values():
            length[(k["method"], k["recipe"], f)] += 1
        for row in csv.DictReader(open(f"labels/small_test_judgments_fold{f}.csv")):
            j = row["resolved_judgment"]
            if j not in ("met", "not_met", "uncertain"):
                sys.exit(f"fold {f}: {row['recording_id']} {row['cid']} has resolved_judgment {j!r}")
            k = key[(row["recipe"], row["cid"])]
            recs[row["recording_id"]] = row["recipe"]
            if j != "met":
                broken[(k["method"], row["recording_id"])][j].append(k["original_id"])

    def names(m, rid):
        b = broken[(m, rid)]
        return ", ".join(b["not_met"] + [f"{c} (u)" for c in b["uncertain"]]) or "-"

    print("# Small test scores (two folds, all 32 recordings)\n")
    print("Range: uncertain counted as met / as not met.\n")
    for scope in RECIPES + ["pooled"]:
        rs = sorted((r for r in recs if scope in ("pooled", recs[r])), key=lambda x: (int(x.split("_")[0]), int(x.split("_")[1])))
        normals = [r for r in rs if out[r]["normal"] == "yes"]
        failed = [r for r in rs if out[r]["dish_ok"] == "no"]
        cant = [r for r in rs if out[r]["dish_ok"] == "cant_tell"]
        fine_err = [r for r in rs if out[r]["normal"] == "no" and out[r]["dish_ok"] == "yes"]
        print(f"## {scope}\n")
        print("| Method | Necessity | Coverage | Fine-dish erroneous flagged | Length (fold 1 / fold 2) |")
        print("|---|---|---|---|---|")
        for m in ("A", "B"):
            nec_hi = sum(not broken[(m, r)]["not_met"] for r in normals)
            nec_lo = sum(not broken[(m, r)]["not_met"] and not broken[(m, r)]["uncertain"] for r in normals)
            cov_lo = sum(bool(broken[(m, r)]["not_met"]) for r in failed)
            cov_hi = sum(bool(broken[(m, r)]["not_met"] or broken[(m, r)]["uncertain"]) for r in failed)
            fl_lo = sum(bool(broken[(m, r)]["not_met"]) for r in fine_err)
            fl_hi = sum(bool(broken[(m, r)]["not_met"] or broken[(m, r)]["uncertain"]) for r in fine_err)
            ls = [sum(length[(m, rc, f)] for rc in RECIPES if scope in ("pooled", rc)) for f in (1, 2)]
            rng = lambda a, b: f"{a}" if a == b else f"{a}-{b}"
            print(f"| {m} | {rng(nec_hi, nec_lo)} / {len(normals)} | {rng(cov_lo, cov_hi)} / {len(failed)} | "
                  f"{rng(fl_lo, fl_hi)} / {len(fine_err)} | {ls[0]} / {ls[1]} |")
        print()
        if scope == "pooled":
            continue
        print("| Recording | Half | Normal | dish_ok | A breaks | B breaks |")
        print("|---|---|---|---|---|---|")
        for r in rs:
            print(f"| {r} | {out[r]['half']} | {out[r]['normal']} | {out[r]['dish_ok']} | {names('A', r)} | {names('B', r)} |")
        if cant:
            print(f"\nLeft out of coverage (dish_ok=cant_tell): {', '.join(cant)}")
        print()


if __name__ == "__main__":
    main()
