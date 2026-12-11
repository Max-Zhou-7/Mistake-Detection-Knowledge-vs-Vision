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

Rescore (`--rescore`, Zilu 2026-12-11) adds, per method, recipe and pooled:
- necessity over every fine dish (dish_ok=yes, normal or not): recordings meeting every condition, plus per condition
  the fine dishes that break it;
- explained coverage: a dish_ok=no recording counts as caught only if a broken condition has explains=yes in
  labels/small_test_explains.csv (that condition, not met, accounts for the recorded failure reason).

  python scripts/score_small_test.py > docs/small_test_results_raw.md
  python scripts/score_small_test.py --rescore > docs/small_test_rescore_raw.md
"""
import csv
import sys
from collections import defaultdict

RECIPES = ["microwaveeggsandwich", "sautedmushrooms"]


def main():
    rescore = "--rescore" in sys.argv
    out = {r["recording_id"]: r for r in csv.DictReader(open("labels/small_test_outcomes.csv"))}
    broken = defaultdict(lambda: {"not_met": [], "uncertain": []})  # (method, recording) -> condition ids
    length = defaultdict(int)  # (method, recipe, fold)
    recs = {}  # recording -> recipe
    cond = {}  # (fold, recipe, cid) -> (method, original_id)
    expl = {}
    if rescore:
        for e in csv.DictReader(open("labels/small_test_explains.csv")):
            if e["explains"] not in ("yes", "no"):
                sys.exit(f"explains sheet: {e['recording_id']} {e['cid']} has explains {e['explains']!r}")
            expl[(e["recording_id"], e["cid"])] = e["explains"] == "yes"
    bcid = defaultdict(lambda: {"not_met": [], "uncertain": []})  # (method, recording) -> cids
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
                bcid[(k["method"], row["recording_id"])][j].append(row["cid"])

    def names(m, rid):
        b = broken[(m, rid)]
        return ", ".join(b["not_met"] + [f"{c} (u)" for c in b["uncertain"]]) or "-"

    if rescore:
        return rescore_report(out, recs, broken, bcid, expl, length)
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


def rescore_report(out, recs, broken, bcid, expl, length):
    rng = lambda a, b: f"{a}" if a == b else f"{a}-{b}"
    order = lambda x: (int(x.split("_")[0]), int(x.split("_")[1]))
    print("# Small test rescore (two folds, all 32 recordings)\n")
    print("Ranges: uncertain counted as met / as not met. Necessity over every fine dish (dish_ok=yes); coverage counts")
    print("a failed dish only if a broken condition explains its recorded failure (labels/small_test_explains.csv).\n")
    for scope in RECIPES + ["pooled"]:
        rs = sorted((r for r in recs if scope in ("pooled", recs[r])), key=order)
        fine = [r for r in rs if out[r]["dish_ok"] == "yes"]
        failed = [r for r in rs if out[r]["dish_ok"] == "no"]
        print(f"## {scope}\n")
        print("| Method | Necessity (fine dishes) | of which normal | Explained coverage | Length (fold 1 / fold 2) |")
        print("|---|---|---|---|---|")
        for m in ("A", "B"):
            ok_hi = [r for r in fine if not broken[(m, r)]["not_met"]]
            ok_lo = [r for r in ok_hi if not broken[(m, r)]["uncertain"]]
            nrm = [r for r in fine if out[r]["normal"] == "yes"]
            n_hi = sum(r in ok_hi for r in nrm)
            n_lo = sum(r in ok_lo for r in nrm)
            c_lo = sum(any(expl[(r, c)] for c in bcid[(m, r)]["not_met"]) for r in failed)
            c_hi = sum(any(expl[(r, c)] for c in bcid[(m, r)]["not_met"] + bcid[(m, r)]["uncertain"]) for r in failed)
            ls = [sum(length[(m, rc, f)] for rc in RECIPES if scope in ("pooled", rc)) for f in (1, 2)]
            print(f"| {m} | {rng(len(ok_hi), len(ok_lo))} / {len(fine)} | {rng(n_hi, n_lo)} / {len(nrm)} | "
                  f"{rng(c_lo, c_hi)} / {len(failed)} | {ls[0]} / {ls[1]} |")
        print()
        if scope == "pooled":
            continue
        print("Conditions failing on fine dishes (not met; u = uncertain only):\n")
        print("| Method | Condition | Not met on | Uncertain on |")
        print("|---|---|---|---|")
        for m in ("A", "B"):
            per = defaultdict(lambda: ([], []))
            for r in fine:
                for c in broken[(m, r)]["not_met"]:
                    per[c][0].append(r)
                for c in broken[(m, r)]["uncertain"]:
                    per[c][1].append(r)
            for c in sorted(per, key=lambda c: (-len(per[c][0]), -len(per[c][1]), c)):
                print(f"| {m} | {c} | {', '.join(per[c][0]) or '-'} | {', '.join(per[c][1]) or '-'} |")
        print()
        print("Failed dishes: broken conditions, * = explains the recorded failure:\n")
        print("| Recording | Failure reason | A breaks | B breaks |")
        print("|---|---|---|---|")
        for r in failed:
            def lab(m):
                b = bcid[(m, r)]
                ids = broken[(m, r)]
                items = [f"{o}{'*' if expl[(r, c)] else ''}" for o, c in zip(ids["not_met"], b["not_met"])]
                items += [f"{o}{'*' if expl[(r, c)] else ''} (u)" for o, c in zip(ids["uncertain"], b["uncertain"])]
                return ", ".join(items) or "-"
            print(f"| {r} | {out[r]['reason']} | {lab('A')} | {lab('B')} |")
        print()


if __name__ == "__main__":
    main()
