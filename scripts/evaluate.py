"""Score run_vlm.py outputs (results/<run>/raw.jsonl). No GPU or extra packages needed.

Main metrics, per (run, condition, step_named, level):
  mistake_rate  share of mistaken clips answered YES   (recall on mistakes, true-positive rate)
  correct_rate  share of correct clips answered NO     (true-negative rate)
  balanced      mean of the two
  pair_acc      share of pairs where BOTH clips are right. A pair is one correct and one mistaken clip of the
                same step (same step_id) in the same task; every such combination counts as one pair.
                A model that ignores the video gives the same answer to both clips, so it scores 0 here.
95% intervals for the main metrics come from a recording-level bootstrap: whole recordings are resampled with
replacement (--boot times, fixed --seed), because clips from one recording are not independent.
Secondary: precision, recall and F1 for mistake=YES; unparsed = no YES/NO found (counted as wrong);
bad_fmt = answers missing the MISTAKE:/WHAT: labels (still scored if the YES/NO is clear).

Runs made with run_vlm.py --score-logits also get auc: ROC AUC of p_yes (mistaken clips should score higher;
ties count half). With --judgments (results/<run>/judgments.jsonl from judge_what.py), mistaken clips also get
right_strict (answered YES and the judge says MATCH) and right_lenient (MATCH or PARTIAL), as shares of all
mistaken clips. Both get bootstrap intervals.

Order errors and Missing Step are not single-clip questions (see CLAUDE.md). Use --exclude-tags to drop clips
whose only tags are those, once the clip set contains them.

Example:
  python scripts/evaluate.py results/smoke_pinwheels_qwen3vl8b_12238030 results/smoke_pinwheels_qwen3vl8b_12238322
  python scripts/evaluate.py results/<run> --csv results/<run>/metrics.csv
  python scripts/evaluate.py results/<run> --tags labels/mistake_tags.csv   # split by mistake label

With --tags, each (run, ..., level) is split by mistake label (CLAUDE.md, "Mistake labels"): one group per
what_happened+what_should_happen combination (e.g. seen+needs_rule), plus the two margins (Q1=seen, Q2=obvious, ...).
If the tags file has a severity column, also per severity (sev=critical, ...) and per severity on only the rows
whose severity can't change however their cant_tell values are resolved (sev=harmless sure, ...; is_sure in
derive_severity.py) and on the rest (sev=harmless from cant_tell, ...). Correct clips are in every group.
A group holds that label's mistaken clips plus ALL correct clips, so mistake_rate is per label and pair_acc only
counts pairs whose mistaken clip has that label. Files with the old single 'tag' column are still accepted.
Also per level, mistaken clips split by whether the rule they break is in that level's prompt (rule=in prompt:
level >= rule_first_level; rule=not in prompt: a lower level, or not_in_levels; rule=not needed: obvious). With
--judgments this gives the right-reason rate split by whether the required rule is in the prompt.
"""
import argparse, collections, csv, json, random, sys
from pathlib import Path

from answers import parse  # scripts/answers.py
from derive_severity import is_sure  # scripts/derive_severity.py


def auc(rows):
    """ROC AUC of p_yes for mistaken vs correct clips (Mann-Whitney; ties count 0.5)."""
    pos = [r["p_yes"] for r in rows if r["gt_mistake"] == "YES"]
    neg = sorted(r["p_yes"] for r in rows if r["gt_mistake"] == "NO")
    if not pos or not neg:
        return float("nan")
    import bisect
    wins = sum(bisect.bisect_left(neg, p) + 0.5 * (bisect.bisect_right(neg, p) - bisect.bisect_left(neg, p)) for p in pos)
    return wins / (len(pos) * len(neg))


def load(run_dir):
    run_dir = Path(run_dir)
    cfg = json.load(open(run_dir / "config.json"))
    rows = [json.loads(l) for l in open(run_dir / "raw.jsonl")]
    style = cfg.get("step_style", "statement")  # runs before --step-style existed used the statement wording
    for r in rows:
        r["run"] = run_dir.name
        r["wording"] = cfg.get("wording", "w1")  # runs before --wording existed used w1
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
    # Pairs: every (correct clip, mistaken clip) of the same step. Count them per step instead of listing them:
    # pairs = n_correct * n_mistaken, both right = correct-and-right * mistaken-and-right.
    per_step = collections.defaultdict(lambda: [0, 0, 0, 0])  # n_cor, n_cor_right, n_mis, n_mis_right
    for r in rows:
        c = per_step[r["step_id"]]
        i = 2 if r["gt_mistake"] == "YES" else 0
        c[i] += 1
        c[i + 1] += correct(r)
    n_pairs = sum(a * c for a, _, c, _ in per_step.values())
    both = sum(b * d for _, b, _, d in per_step.values())
    prec, rec = safe(tp, tp + fp), safe(tp, len(mis))
    return {
        "n_recordings": len({r["recording_id"] for r in rows}),
        "n_mistake": len(mis), "n_correct": len(cor), "n_pairs": n_pairs,
        "mistake_rate": rec, "correct_rate": safe(tn, len(cor)),
        "balanced": (rec + safe(tn, len(cor))) / 2,
        "pair_acc": safe(both, n_pairs),
        "precision": prec, "recall": rec, "f1": safe(2 * prec * rec, prec + rec),
        "auc": auc(rows) if rows and all("p_yes" in r for r in rows) else float("nan"),
        "right_strict": safe(sum(r.get("verdict") == "MATCH" for r in mis), len(mis)),
        "right_lenient": safe(sum(r.get("verdict") in ("MATCH", "PARTIAL") for r in mis), len(mis)),
        "unparsed": sum(r["pred_mistake"] is None for r in rows),
        "bad_format": sum(not r["format_ok"] for r in rows),
    }


MAIN = ["mistake_rate", "correct_rate", "balanced", "pair_acc"]
EXTRA = []  # "auc", "right_strict", "right_lenient" when the inputs have them (set in main)


def bootstrap(rows, n_boot, seed):
    """Percentile 95% intervals for MAIN metrics, resampling recordings with replacement."""
    by_rec = collections.defaultdict(list)
    for r in rows:
        by_rec[r["recording_id"]].append(r)
    recs = sorted(by_rec)
    rng = random.Random(seed)
    draws = {m: [] for m in MAIN + EXTRA}
    for _ in range(n_boot):
        sample = [r for rec in rng.choices(recs, k=len(recs)) for r in by_rec[rec]]
        sc = score(sample)
        for m in MAIN + EXTRA:
            if sc[m] == sc[m]:  # skip nan (e.g. a resample with no mistaken clips)
                draws[m].append(sc[m])
    out = {}
    for m, v in draws.items():
        v.sort()
        out[m + "_lo"] = v[int(0.025 * (len(v) - 1))] if v else float("nan")
        out[m + "_hi"] = v[int(0.975 * (len(v) - 1))] if v else float("nan")
    return out


RULE_GROUPS = ["rule=in prompt", "rule=not in prompt", "rule=not needed"]


def rule_group(wsh, first_level, level):
    """Is the rule this mistake breaks in the prompt at this level? Levels are cumulative, so yes from
    rule_first_level on. not_in_levels rules (first_level 'none' with needs_rule) are never in the prompt."""
    if wsh == "obvious":
        return "rule=not needed"
    if first_level.isdigit() and int(level) >= int(first_level):
        return "rule=in prompt"
    return "rule=not in prompt"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="results/<run> folders")
    ap.add_argument("--exclude-tags", nargs="*", default=["Order Error", "Missing Step"],
                    help="drop mistaken clips whose tags are ALL in this list")
    ap.add_argument("--csv", help="also write the table here")
    ap.add_argument("--tags", help="labels/mistake_tags.csv; adds a per-tag split (column 'tag')")
    ap.add_argument("--clips-from", help="results/<run>: keep only clips that appear in that run (same clip set)")
    ap.add_argument("--judgments", help="judgments.jsonl from judge_what.py (same run); adds right-reason rates")
    ap.add_argument("--boot", type=int, default=1000, help="bootstrap resamples (0 = no intervals)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rows = [r for d in args.runs for r in load(d)]
    if args.clips_from:
        keep_clips = {json.loads(l)["clip"] for l in open(Path(args.clips_from) / "raw.jsonl")}
        n0 = len({r["clip"] for r in rows})
        rows = [r for r in rows if r["clip"] in keep_clips]
        print(f"--clips-from: kept {len({r['clip'] for r in rows})} of {n0} clips", file=sys.stderr)
    if args.judgments:
        verdict = {(j["clip"], j["pred_what"]): j["verdict"] for j in map(json.loads, open(args.judgments))}
        for r in rows:
            if r["condition"] != "text_only" and r["gt_mistake"] == "YES" and r["pred_mistake"] == "YES":
                r["verdict"] = verdict.get((r["clip"], r["pred_what"] or ""))
        missing = sum(1 for r in rows if "verdict" in r and r["verdict"] is None)
        if missing:
            print(f"warning: {missing} caught mistakes have no judgment (counted as not right)", file=sys.stderr)
        EXTRA.extend(["right_strict", "right_lenient"])
    if all("p_yes" in r for r in rows):
        EXTRA.insert(0, "auc")
    excl = set(args.exclude_tags)
    keep = [r for r in rows if not (r["gt_tags"] and set(r["gt_tags"].split(";")) <= excl)]
    if len(keep) < len(rows):
        print(f"dropped {len(rows) - len(keep)} answers on clips tagged only {sorted(excl)}", file=sys.stderr)

    tag_of = {}  # (recording, clip) -> list of group names
    rule_of = {}  # (recording, clip) -> (what_should_happen, rule_first_level), for the rule-in-prompt split
    if args.tags:
        for t in csv.DictReader(open(args.tags)):
            if t.get("what_happened"):
                wh, wsh = t["what_happened"], t["what_should_happen"]
                tag_of[(t["video_id"], t["clip"])] = [f"{wh}+{wsh}", f"Q1={wh}", f"Q2={wsh}"]
                rule_of[(t["video_id"], t["clip"])] = (wsh, t.get("rule_first_level", ""))
                if t.get("severity"):  # severity split; "sure" = resolving its cant_tell values can't change it
                    tag_of[(t["video_id"], t["clip"])].append(f"sev={t['severity']}")
                    if is_sure(t):
                        tag_of[(t["video_id"], t["clip"])].append(f"sev={t['severity']} sure")
                    else:  # a cant_tell, resolved the other way, would change the severity
                        tag_of[(t["video_id"], t["clip"])].append(f"sev={t['severity']} from cant_tell")
            else:
                tag_of[(t["video_id"], t["clip"])] = [t["tag"]]
        n_untagged = len({r["clip"] for r in keep if r["gt_mistake"] == "YES" and (r["recording_id"], r["clip"]) not in tag_of})
        if n_untagged:
            print(f"warning: {n_untagged} mistaken clips have no tag; they appear only under tag 'all'", file=sys.stderr)
    groups = collections.defaultdict(list)
    for r in keep:
        base = (r["run"], r["wording"], r["condition"], r["step_mode"], r["level"])
        groups[base + ("all",)].append(r)
        if args.tags:
            if r["gt_mistake"] == "NO":
                for t in sorted({g for gs in tag_of.values() for g in gs}):
                    groups[base + (t,)].append(r)
                if rule_of:
                    for g in RULE_GROUPS:
                        groups[base + (g,)].append(r)
            else:
                for t in tag_of.get((r["recording_id"], r["clip"]), []):
                    groups[base + (t,)].append(r)
                if (r["recording_id"], r["clip"]) in rule_of:
                    groups[base + (rule_group(*rule_of[(r["recording_id"], r["clip"])], r["level"]),)].append(r)
    order = {"video": 0, "text_only": 1}
    def tag_key(t):  # all, combinations, Q1 margins, Q2 margins, severity, rule in prompt (old tags with combinations)
        return (t != "all", t.startswith(("Q", "sev=", "rule=")), t.startswith(("Q2=", "sev=", "rule=")),
                t.startswith(("sev=", "rule=")), t.startswith("rule="), t)
    keys = sorted(groups, key=lambda k: (k[0], k[1], order.get(k[2], 9), k[3] != "unnamed", k[3], k[4], tag_key(k[5])))
    table = []
    for k in keys:
        t = {"run": k[0], "wording": k[1], "condition": k[2], "step": k[3], "level": k[4], "tag": k[5],
             **score(groups[k])}
        if args.boot:
            t.update(bootstrap(groups[k], args.boot, args.seed))
        table.append(t)

    def cell(t, m):
        if args.boot:
            return f"{t[m]:.2f} [{t[m + '_lo']:.2f},{t[m + '_hi']:.2f}]"
        return f"{t[m]:.2f}"

    w = 17 if args.boot else 6
    cols = MAIN + EXTRA
    head = (f"{'run':36s} {'wd':2s} {'cond':10s} {'step':11s} {'L':1s} {'label':29s} {'rec':>3s} {'nM':>3s} {'nC':>3s} {'pairs':>5s}  "
            + " ".join(f"{m[:w]:>{w}s}" for m in cols) + f"  {'f1':>5s} unpars badfmt")
    print(head)
    print("-" * len(head))
    for t in table:
        print(f"{t['run'][-36:]:36s} {t['wording']:2s} {t['condition']:10s} {t['step']:11s} {t['level']:1d} {t['tag']:29s} "
              f"{t['n_recordings']:3d} {t['n_mistake']:3d} {t['n_correct']:3d} {t['n_pairs']:5d}  "
              + " ".join(f"{cell(t, m):>{w}s}" for m in cols) + f"  {t['f1']:5.2f} {t['unparsed']:6d} {t['bad_format']:6d}")

    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]))
            w.writeheader()
            w.writerows(table)


if __name__ == "__main__":
    main()
