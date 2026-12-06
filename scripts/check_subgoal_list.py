"""Rule checks for a generated conditions list (docs/subgoal_prediction_plan.md, approved scope).

Checks: the four fields present and non-empty; ids unique; no measurements (digits, number words, units) in
`condition` or `good_enough`; `when` is 'end' or '<step number> <text>'. Reports, as hints only: conditions that
look implicit (hygiene / food safety / personal safety keywords), conditions per step, and steps without one.

  python scripts/check_subgoal_list.py results/subgoal_gen_dev_<jobid>/pinwheels_conditions.yaml
Exit code 1 if any rule fails.
"""
import re
import sys
from collections import Counter

import yaml

UNITS = (r"\b(inch|inches|cm|mm|minute|minutes|min|second|seconds|sec|hour|hours|degree|degrees|°|cup|cups|tbsp|"
         r"tsp|tablespoons?|teaspoons?|grams?|g|kg|oz|ounces?|ml|liters?|litres?|pounds?|lb|watts?|percent|%)\b")
NUMBER_WORDS = r"\b(one|two|three|four|five|six|seven|eight|nine|ten|half|quarter|dozen)\b"
IMPLICIT = r"\b(hygien\w*|clean\w*|contaminat\w*|dirty|lick\w*|hands?|mouth|safe\w*|burn\w*|injur\w*|fire|raw|" \
           r"undercooked|cooked through|spoil\w*|dropped|floor)\b"


def main(path):
    d = yaml.safe_load(open(path))
    conds = d["conditions"]
    problems = []
    ids = Counter(c.get("id") for c in conds)
    problems += [f"duplicate id {i}" for i, n in ids.items() if n > 1]
    for c in conds:
        cid = c.get("id", "?")
        for f in ("id", "condition", "when", "good_enough"):
            if not str(c.get(f, "")).strip():
                problems.append(f"{cid}: empty {f}")
        for f in ("condition", "good_enough"):
            t = str(c.get(f, ""))
            for pat, what in ((r"\d", "digit"), (UNITS, "unit"), (NUMBER_WORDS, "number word")):
                m = re.search(pat, t, re.I)
                if m:
                    problems.append(f"{cid}: {what} {m.group(0)!r} in {f}")
        if not (c.get("when") == "end" or re.match(r"^\d+ \S", str(c.get("when")))):
            problems.append(f"{cid}: bad when {c.get('when')!r}")

    print(f"{path}: {len(conds)} conditions")
    implicit = [c["id"] for c in conds if re.search(IMPLICIT, c["condition"], re.I)]
    print(f"  look implicit ({len(implicit)}): {', '.join(implicit) or 'none'}")
    per_when = Counter(c["when"] for c in conds)
    for w, n in sorted(per_when.items(), key=lambda x: (x[0] == "end", x[0])):
        print(f"  {n} x {w}")
    print(f"  rule problems: {len(problems)}")
    for p in problems:
        print(f"    - {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(max(main(p) for p in sys.argv[1:]))
