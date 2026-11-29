"""Score run_vlm.py outputs (results/<run>/raw.jsonl). No GPU or extra packages needed.

Main metrics, per (run, condition, step_named, level):
  mistake_rate  share of mistaken clips answered YES   (recall on mistakes, true-positive rate)
  correct_rate  share of correct clips answered NO     (true-negative rate)
  balanced      mean of the two
  pair_acc      share of pairs where BOTH clips are right. A pair is one correct and one mistaken clip of the
                same step (same step_id) in the same task; every such combination counts as one pair.
                A model that ignores the video gives the same answer to both clips, so it scores 0 here.
Secondary: precision, recall and F1 for mistake=YES; unparsed = no YES/NO found (counted as wrong);\nbad_fmt = answers missing the MISTAKE:/WHAT: labels (still scored if the YES/NO is clear).

Order errors and Missing Step are not single-clip questions (see CLAUDE.md). Use --exclude-tags to drop clips
whose only tags are those, once the clip set contains them.

Example:
  python scripts/evaluate.py results/smoke_pinwheels_qwen3vl8b_12238030 results/smoke_pinwheels_qwen3vl8b_12238322
  python scripts/evaluate.py results/<run> --csv results/<run>/metrics.csv
"""
import argparse, collections, csv, itertools, json, sys
from pathlib import Path

from answers import parse  # scripts/answers.py


def load(run_dir):
    run_dir = Path(run_dir)
    cfg = json.load(open(run_dir / "config.json"))
    rows = [json.loads(l) for l in open(run_dir / "raw.jsonl")]
    style = cfg.get("step_style", "statement")  # runs before --step-style existed used the statement wording
    for r in rows:
        r["run"] = run_dir.name
        r["step_mode"] = (r.get("step_style") or style) if r.get("step_named") else "unnamed"
        r["pred_mistake"], r["pred_what"], r["format_ok"] = parse(r["raw_answer"])  # re-parse: same rules for old runs
    return rows


def correct(r):
    return r["pred_mistake"] == r["gt_mistake"]


def safe(a, b):
    return a / b if b else float("nan")


def score(rows):
    mis = [r for r in rows if r["gt_mistake"] == "YES"]
    cor = [r for r in rows if r["gt_mistake"] == "NO"]
    tp = sum(r["pred_mistake"] == "YES" for r in mis)
    fp = sum(r["pred_mistake"] == "YES" for r in cor)
    tn = sum(r["pred_mistake"] == "NO" for r in cor)
    by_step = collections.defaultdict(lambda: ([], []))
    for r in rows:
        by_step[r["step_id"]][r["gt_mistake"] == "YES"].append(r)
    pairs = [(c, m) for c_list, m_list in by_step.values() for c, m in itertools.product(c_list, m_list)]
    prec, rec = safe(tp, tp + fp), safe(tp, len(mis))
    return {
        "n_mistake": len(mis), "n_correct": len(cor), "n_pairs": len(pairs),
        "mistake_rate": rec, "correct_rate": safe(tn, len(cor)),
        "balanced": (rec + safe(tn, len(cor))) / 2,
        "pair_acc": safe(sum(correct(c) and correct(m) for c, m in pairs), len(pairs)),
        "precision": prec, "recall": rec, "f1": safe(2 * prec * rec, prec + rec),
        "unparsed": sum(r["pred_mistake"] is None for r in rows),
        "bad_format": sum(not r["format_ok"] for r in rows),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="results/<run> folders")
    ap.add_argument("--exclude-tags", nargs="*", default=["Order Error", "Missing Step"],
                    help="drop mistaken clips whose tags are ALL in this list")
    ap.add_argument("--csv", help="also write the table here")
    args = ap.parse_args()

    rows = [r for d in args.runs for r in load(d)]
    excl = set(args.exclude_tags)
    keep = [r for r in rows if not (r["gt_tags"] and set(r["gt_tags"].split(";")) <= excl)]
    if len(keep) < len(rows):
        print(f"dropped {len(rows) - len(keep)} answers on clips tagged only {sorted(excl)}", file=sys.stderr)

    groups = collections.defaultdict(list)
    for r in keep:
        groups[(r["run"], r["condition"], r["step_mode"], r["level"])].append(r)
    order = {"video": 0, "text_only": 1}
    keys = sorted(groups, key=lambda k: (k[0], order.get(k[1], 9), k[2] != "unnamed", k[2], k[3]))
    table = [{"run": k[0], "condition": k[1], "step": k[2], "level": k[3], **score(groups[k])} for k in keys]

    cols = ["mistake_rate", "correct_rate", "balanced", "pair_acc", "precision", "recall", "f1"]
    head = f"{'run':38s} {'cond':9s} {'step':11s} {'L':>1s}  {'nM':>3s} {'nC':>3s} {'pairs':>5s}  " + " ".join(f"{c[:8]:>8s}" for c in cols) + "  unparsed bad_fmt"
    print(head)
    print("-" * len(head))
    for t in table:
        vals = " ".join(f"{t[c]:8.2f}" for c in cols)
        print(f"{t['run'][-38:]:38s} {t['condition']:9s} {t['step']:11s} {t['level']:>1d}  {t['n_mistake']:3d} {t['n_correct']:3d} {t['n_pairs']:5d}  {vals}  {t['unparsed']:8d} {t['bad_format']:7d}")

    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]))
            w.writeheader()
            w.writerows(table)


if __name__ == "__main__":
    main()
