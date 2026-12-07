"""Method B's extra input (docs/small_test.md): the half-1 mistakes of a recipe and their observed consequences.

For every erroneous half-1 recording (labels/small_test_split.csv): each error step's recipe text, error tag(s), the
annotators' error description and, if present, the annotated `modified_description` (what was done instead), from
annotation_json/error_annotations.json; plus the recording's finished-dish outcome (dish_ok, reason) from the
outcomes file. Recordings are renamed R1, R2, ... so no id reaches the prompt. Half-2 recordings are never read:
the script selects half-1 ids before touching the error file and refuses to write anything for a half-2 id.

--half 2 (two-fold version) does the same for half 2 and never reads half-1 ids. Writes
knowledge/<recipe>_half<h>_mistakes.txt (the exact text put in the prompt's {mistakes}), prints only the count of
recordings (never the text), and refuses to overwrite it.

  python scripts/half1_mistakes.py --recipe sautedmushrooms --outcomes labels/small_test_outcomes.csv
  python scripts/half1_mistakes.py --recipe pinwheels --outcomes labels/recording_outcomes.csv   # dev
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

ERR = Path("external/captaincook4d_annotations/annotation_json/error_annotations.json")


def clean(t):
    t = t.split("-", 1)[1] if "-" in t else t
    return re.sub(r"\s+", " ", t).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipe", required=True)
    ap.add_argument("--outcomes", required=True, help="csv with recording_id, dish_ok, reason")
    ap.add_argument("--half", choices=["1", "2"], default="1")
    a = ap.parse_args()
    other = {"1": "2", "2": "1"}[a.half]
    dest = Path("knowledge") / f"{a.recipe}_half{a.half}_mistakes.txt"
    if dest.exists():
        sys.exit(f"{dest} exists; never overwritten")
    split = [r for r in csv.DictReader(open("labels/small_test_split.csv")) if r["recipe"] == a.recipe]
    half1 = [r["recording_id"] for r in split if r["half"] == a.half and r["normal"] == "no"]  # this half
    half2 = {r["recording_id"] for r in split if r["half"] == other}  # the held-out half
    outcome = {r["recording_id"]: r for r in csv.DictReader(open(a.outcomes))}
    errs = {r["recording_id"]: r for r in json.load(open(ERR)) if r["recording_id"] in half1}

    blocks = []
    for i, rid in enumerate(sorted(half1, key=lambda x: int(x.split("_")[1])), 1):
        assert rid not in half2
        o = outcome[rid]
        dish = {"yes": "came out fine", "no": "came out wrong", "cant_tell": "could not be judged"}[o["dish_ok"]]
        lines = [f"Cook R{i}. Finished dish: {dish} ({o['reason']})."]
        seen = set()
        for s in errs[rid]["step_annotations"]:
            for e in s.get("errors", []):
                line = f'  - step "{clean(s["description"])}": {e["tag"]}: {e["description"].strip()}'
                mod = clean(s.get("modified_description") or "")
                if mod and "skip" not in mod.lower() and mod.lower() != clean(s["description"]).lower():
                    line += f" (done instead: {mod})"
                if line not in seen:  # a repeated step with the same error is listed once
                    seen.add(line)
                    lines.append(line)
        blocks.append("\n".join(lines))
    dest.write_text("\n\n".join(blocks) + "\n")
    print(f"{dest}: {len(blocks)} half-{a.half} erroneous recordings")


if __name__ == "__main__":
    main()
