"""Write the clip list (recording_id, step_id, occurrence) for one CaptainCook4D recipe.

Keeps every step that has a segment (start_time >= 0). Drops steps whose only error tags are Order Error and/or
Missing Step: those need per-video questions, not single clips (see CLAUDE.md).

Example: python scripts/make_clip_list.py --activity 10 --out configs/pinwheels_clips.csv
"""
import argparse, collections, csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANN = ROOT / "external" / "captaincook4d_annotations" / "annotation_json" / "error_annotations.json"
NOT_SINGLE_CLIP = {"Order Error", "Missing Step"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--activity", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows, dropped = [], collections.Counter()
    for rec in json.load(open(ANN)):
        if rec["activity_id"] != args.activity:
            continue
        seen = collections.Counter()
        for s in rec["step_annotations"]:
            seen[s["step_id"]] += 1  # count every occurrence, so occurrence numbers match extract_clips.py
            tags = {e["tag"] for e in s.get("errors", [])}
            if s["start_time"] < 0:
                dropped["no segment"] += 1
                continue
            if tags and tags <= NOT_SINGLE_CLIP:
                dropped["order/missing only"] += 1
                continue
            rows.append({"recording_id": rec["recording_id"], "step_id": s["step_id"],
                         "occurrence": seen[s["step_id"]], "why": ";".join(sorted(tags)) or "correct"})
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n_mis = sum(r["why"] != "correct" for r in rows)
    print(f"{len(rows)} clips ({len(rows) - n_mis} correct, {n_mis} mistaken) from "
          f"{len({r['recording_id'] for r in rows})} recordings; dropped {dict(dropped)}")


if __name__ == "__main__":
    main()
