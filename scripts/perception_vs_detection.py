"""Perception (Q1) vs right-reason detection, on mistaken clips. No GPU needed.

1. Perception accuracy (run_perception.py output), per condition (video / text_only) x clip type (mistaken /
   correct), and for mistaken clips by what_happened (from --tags, the reviewed labels).
2. For mistaken clips, per (step mode, level) of a run_vlm.py run, a 2x2 table:
   perception right / wrong (video condition)  x  caught for the right reason yes / no.
   Right reason = answered YES and the judge (judge_what.py) says MATCH (with --lenient: MATCH or PARTIAL).
   Cells are shares of all mistaken clips; also P(right reason | perception right) and
   P(right reason | perception wrong).
95% intervals: recording-level bootstrap (--boot resamples, fixed --seed), as in evaluate.py.

Example:
  python scripts/perception_vs_detection.py --perception results/perception_pinwheels_qwen3vl8b_<job> \
      --detection results/pinwheels_qwen3vl8b_w1_12239243 \
      --judgments results/pinwheels_qwen3vl8b_w1_12239243/judgments.jsonl --csv results/perception_..._2x2.csv
"""
import argparse, collections, csv, json, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import load  # noqa: E402  (re-parses answers the same way as evaluate.py)


def boot(units, stat, n_boot, seed):
    """units: {recording: [items]}; stat(list of items) -> dict of floats. Returns value, lo, hi per key."""
    recs = sorted(units)
    full = stat([x for r in recs for x in units[r]])
    rng = random.Random(seed)
    draws = collections.defaultdict(list)
    for _ in range(n_boot):
        sample = [x for r in rng.choices(recs, k=len(recs)) for x in units[r]]
        for k, v in stat(sample).items():
            if v == v:
                draws[k].append(v)
    out = {}
    for k, v in full.items():
        d = sorted(draws[k])
        out[k] = (v, d[int(0.025 * (len(d) - 1))] if d else float("nan"), d[int(0.975 * (len(d) - 1))] if d else float("nan"))
    return out


def fmt(t):
    return f"{t[0]:.2f} [{t[1]:.2f},{t[2]:.2f}]"


def safe(a, b):
    return a / b if b else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--perception", required=True)
    ap.add_argument("--detection", required=True)
    ap.add_argument("--judgments", required=True)
    ap.add_argument("--lenient", action="store_true", help="count PARTIAL as right reason")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--csv")
    ap.add_argument("--tags", default="labels/mistake_tags.csv",
                    help="what_happened is read from here (the reviewed labels), not from the perception run's copy")
    args = ap.parse_args()

    P = [json.loads(l) for l in open(Path(args.perception) / "raw.jsonl")]
    wh = {t["clip"]: t["what_happened"] for t in csv.DictReader(open(args.tags))}
    changed = sum(1 for p in P if p["gt_mistake"] == "YES" and wh.get(p["clip"], p["what_happened"]) != p["what_happened"])
    for p in P:
        if p["gt_mistake"] == "YES":
            p["what_happened"] = wh.get(p["clip"], p["what_happened"])
    print(f"what_happened from {args.tags}: differs from the perception run's copy on {changed} items", file=sys.stderr)

    # 1. Perception accuracy
    print("Perception accuracy (share of items answered right; chance is 1/number of options)")
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    for p in P:
        kind = "mistaken" if p["gt_mistake"] == "YES" else "correct"
        groups[(p["condition"], kind)][p["recording_id"]].append(p)
        if kind == "mistaken":
            groups[(p["condition"], "mistaken:" + p["what_happened"])][p["recording_id"]].append(p)
    for key in sorted(groups):
        items = [x for v in groups[key].values() for x in v]
        b = boot(groups[key], lambda xs: {"acc": safe(sum(x["correct"] for x in xs), len(xs)),
                                          "chance": safe(sum(x["chance"] for x in xs), len(xs))}, args.boot, args.seed)
        print(f"  {key[0]:9s} {key[1]:28s} n={len(items):3d}  acc {fmt(b['acc'])}  chance {b['chance'][0]:.2f}")

    # 2. 2x2 on mistaken clips
    perc = {p["clip"]: p["correct"] for p in P if p["condition"] == "video" and p["gt_mistake"] == "YES"}
    ok_verdicts = {"MATCH", "PARTIAL"} if args.lenient else {"MATCH"}
    verdict = {(j["clip"], j["pred_what"]): j["verdict"] for j in map(json.loads, open(args.judgments))}
    D = [r for r in load(args.detection) if r["condition"] == "video" and r["gt_mistake"] == "YES" and r["clip"] in perc]
    missing = {r["clip"] for r in load(args.detection) if r["condition"] == "video" and r["gt_mistake"] == "YES"} - set(perc)
    if missing:
        print(f"warning: {len(missing)} mistaken clips have no perception item; left out", file=sys.stderr)

    def stat(xs):
        n = len(xs)
        c = collections.Counter((x["perc"], x["rr"]) for x in xs)
        pr = c[(True, True)] + c[(True, False)]
        pw = c[(False, True)] + c[(False, False)]
        return {"percR_rrY": safe(c[(True, True)], n), "percR_rrN": safe(c[(True, False)], n),
                "percW_rrY": safe(c[(False, True)], n), "percW_rrN": safe(c[(False, False)], n),
                "rr_given_percR": safe(c[(True, True)], pr), "rr_given_percW": safe(c[(False, True)], pw)}

    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in D:
        rr = r["pred_mistake"] == "YES" and verdict.get((r["clip"], r["pred_what"] or "")) in ok_verdicts
        cells[(r["step_mode"], r["level"])][r["recording_id"]].append({"perc": perc[r["clip"]], "rr": rr})
    print(f"\n2x2 on mistaken clips (right reason = {'MATCH or PARTIAL' if args.lenient else 'MATCH'}); "
          "cells are shares of all mistaken clips")
    print(f"  {'step':11s} L  n   {'perc R & RR':>17s} {'perc R & no RR':>17s} {'perc W & RR':>17s} "
          f"{'perc W & no RR':>17s}   {'P(RR|perc R)':>17s} {'P(RR|perc W)':>17s}")
    table = []
    for key in sorted(cells, key=lambda k: (k[0] != "unnamed", k[0], k[1])):
        n = sum(len(v) for v in cells[key].values())
        b = boot(cells[key], stat, args.boot, args.seed)
        print(f"  {key[0]:11s} {key[1]} {n:3d}  " + " ".join(f"{fmt(b[k]):>17s}" for k in
              ["percR_rrY", "percR_rrN", "percW_rrY", "percW_rrN"]) + "   "
              + " ".join(f"{fmt(b[k]):>17s}" for k in ["rr_given_percR", "rr_given_percW"]))
        table.append({"step": key[0], "level": key[1], "n": n, "right_reason": "lenient" if args.lenient else "strict",
                      **{f"{k}{s}": v[i] for k, v in b.items() for i, s in enumerate(["", "_lo", "_hi"])}})
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]))
            w.writeheader()
            w.writerows(table)


if __name__ == "__main__":
    main()
