"""Make a review sheet for a generated conditions list, so it can be reviewed without editing the generated file.

labels/subgoal_review_<recipe>.csv, columns: row_type, id, condition, when, good_enough, verdict, note.
- row_type=condition: one row per generated condition, text copied for reading. Fill `verdict` with
  keep / not_essential / reword / wrong_when, and `note` (for reword the suggested wording, for wrong_when the
  right step or end).
- row_type=missing: empty rows for conditions the list lacks. Fill condition, when, good_enough, note; leave
  verdict empty. Add more rows if needed (id: missing_<n>).
Refuses to overwrite an existing sheet (a review may be in progress).

  python scripts/make_subgoal_review.py knowledge/microwaveeggsandwich_conditions.yaml
"""
import csv
import sys
from pathlib import Path

import yaml

COLUMNS = ["row_type", "id", "condition", "when", "good_enough", "verdict", "note"]
N_MISSING = 5


def main(path):
    d = yaml.safe_load(open(path))
    dest = Path("labels") / f"subgoal_review_{d['recipe']}.csv"
    if dest.exists():
        sys.exit(f"{dest} exists; never overwritten")
    with open(dest, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        for c in d["conditions"]:
            w.writerow({"row_type": "condition", "id": c["id"], "condition": c["condition"], "when": c["when"],
                        "good_enough": c["good_enough"], "verdict": "", "note": ""})
        for i in range(1, N_MISSING + 1):
            w.writerow({"row_type": "missing", "id": f"missing_{i}", "condition": "", "when": "",
                        "good_enough": "", "verdict": "", "note": ""})
    print(f"{dest}: {len(d['conditions'])} condition rows + {N_MISSING} missing rows")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
