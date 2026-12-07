"""Step times for the small-test recordings, with every error field dropped.

Reads annotation_json/complete_step_annotations.json (step_id, start_time, end_time, description, has_errors) and
writes only recording_id, order, graph_step (the task graph's local step id, matched by step text), start_time,
end_time, text. `has_errors` is never written or printed, so a judge using these times can't see which steps were
annotated as erroneous. Steps with start_time -1 (not performed / no segment) are left out.

  python scripts/step_times.py   # -> labels/small_test_step_times.csv
"""
import csv
import importlib.util
import json
import re
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("gen", Path(__file__).with_name("generate_subgoals.py"))
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

ANN = Path("external/captaincook4d_annotations/annotation_json/complete_step_annotations.json")
OUT = Path("labels/small_test_step_times.csv")


def norm(t, strip_verb=True):
    t = t.split("-", 1)[1] if strip_verb and "-" in t else t
    return re.sub(r"\s+", " ", t).strip().lower()


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists; never overwritten")
    split = list(csv.DictReader(open("labels/small_test_split.csv")))
    ann = json.load(open(ANN))
    rows = []
    for recipe in sorted({r["recipe"] for r in split}):
        steps, _ = gen.load_graph(recipe)
        by_text = {norm(v, False): k for k, v in steps.items()}
        for r in (x for x in split if x["recipe"] == recipe):
            done = [s for s in ann[r["recording_id"]]["steps"] if s["start_time"] != -1]
            done.sort(key=lambda s: s["start_time"])
            for i, s in enumerate(done, 1):
                g = by_text.get(norm(s["description"]))
                if g is None:
                    sys.exit(f"{r['recording_id']}: no graph step for {s['description']!r}")
                rows.append({"recording_id": r["recording_id"], "recipe": recipe, "order": i, "graph_step": g,
                             "start_time": round(s["start_time"], 2), "end_time": round(s["end_time"], 2),
                             "text": steps[g]})
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} steps, {len({r['recording_id'] for r in rows})} recordings")


if __name__ == "__main__":
    main()
