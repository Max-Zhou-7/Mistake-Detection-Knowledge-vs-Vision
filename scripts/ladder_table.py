"""One table for the ladder: version 1 (direct question), version 2 (state checks from the knowledge text, levels 4-5
only; answers given with video / without video) and version 3 (model answers / true answers), per level.

All rows use the same clip set (the clips in the version-3 run) and recording-level bootstrap intervals from
evaluate.py. Version 1 rates, pair accuracy and right-reason come from the generation run; its AUC from the
--score-logits run of the same settings.

Example:
  python scripts/ladder_table.py --v1 results/pinwheels_qwen3vl8b_w1_12239243 \
      --v1-logits results/pinwheels_qwen3vl8b_w1_logits_12242017 --v3 results/ladder_v3_pinwheels_qwen3_14b_12250898 \
      --v2 results/ladder_v2_pinwheels_<job>
"""
import argparse, csv, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLS = ["mistake_rate", "correct_rate", "pair_acc", "auc", "right_strict", "right_lenient"]


def run_eval(run, clips_from, judgments=None, boot=1000):
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        cmd = [sys.executable, str(HERE / "evaluate.py"), run, "--clips-from", clips_from, "--csv", tmp.name,
               "--boot", str(boot)]
        if judgments:
            cmd += ["--judgments", judgments]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        return [r for r in csv.DictReader(open(tmp.name)) if r["tag"] == "all"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v1", required=True)
    ap.add_argument("--v1-logits", required=True)
    ap.add_argument("--v3", required=True)
    ap.add_argument("--v2", help="results/<ladder_v2 run> (optional)")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--csv")
    args = ap.parse_args()

    v1 = run_eval(args.v1, args.v3, str(Path(args.v1) / "judgments.jsonl"), args.boot)
    v1l = {(r["condition"], r["step"], r["level"]): r for r in run_eval(args.v1_logits, args.v3, None, args.boot)}
    v3 = run_eval(args.v3, args.v3, str(Path(args.v3) / "judgments.jsonl"), args.boot)

    rows = []
    for r in v1:
        if r["condition"] != "video" or r["level"] not in ("3", "4", "5"):
            continue
        a = v1l[(r["condition"], r["step"], r["level"])]
        name = "v1 direct, step named" if r["step"] == "expectation" else "v1 direct, step not named"
        rows.append({"version": name, **r, **{k: a[k] for k in a if k.startswith("auc")}})
    if args.v2:
        for r in run_eval(args.v2, args.v3, str(Path(args.v2) / "judgments.jsonl"), args.boot):
            name = {"video": "v2 state checks, video", "text_only": "v2 state checks, no video"}[r["condition"]]
            rows.append({"version": name, **r})
    for r in v3:
        name = {"perc_model": "v3 model answers", "perc_true": "v3 true answers"}[r["condition"]]
        rows.append({"version": name, **r})
    order = ["v1 direct, step not named", "v1 direct, step named", "v2 state checks, no video",
             "v2 state checks, video", "v3 model answers", "v3 true answers"]
    rows.sort(key=lambda r: (r["level"], order.index(r["version"])))

    f = lambda r, m: f"{float(r[m]):.2f} [{float(r[m + '_lo']):.2f},{float(r[m + '_hi']):.2f}]"
    print(f"clips: {rows[0]['n_mistake']} mistaken + {rows[0]['n_correct']} correct, {rows[0]['n_recordings']} recordings")
    print(f"{'L':1s} {'version':26s} " + " ".join(f"{c:>17s}" for c in COLS))
    for r in rows:
        print(f"{r['level']:1s} {r['version']:26s} " + " ".join(f"{f(r, c):>17s}" for c in COLS))
    if args.csv:
        keys = ["version", "level", "n_mistake", "n_correct"] + [c + s for c in COLS for s in ("", "_lo", "_hi")]
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
