"""Evidence (4) for later_trouble: how long each downstream step took, against its median in the normal recordings.

For every row of labels/mistake_tags.csv, lists the steps that are downstream of the mistake's step in the task
graph (external/.../task_graphs/{task}.json) and happen after the mistake in the same recording, with
duration / median duration of that step in the normal recordings (data_splits/*_normal.json). Repeated steps
(e.g. 102, "continue slicing") are pooled over all their occurrences for the median, and a later occurrence of
the mistake's own step counts as downstream. ratio >= 1.5 is flagged. Whether the flagged step involves the same
object as the mistake is judged by hand (OBJECTS lists each step's objects to help); the result goes in `note`.

Output: labels/later_step_durations.csv (one row per mistake x downstream step occurrence); also read by
make_review_sheets.py.

  python scripts/later_step_durations.py --task pinwheels --activity 10
"""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path
from statistics import median

ANN = Path("external/captaincook4d_annotations")
# objects each Pinwheels step handles (for the same-object check; written from the step texts)
OBJECTS = {
    "115": "tortilla, cutting board", "113": "knife, nut butter", "112": "tortilla, knife, nut butter",
    "118": "knife, paper towel", "111": "knife, jelly", "107": "tortilla, knife, jelly", "104": "knife, paper towel",
    "116": "tortilla", "110": "tortilla, toothpicks", "114": "tortilla, knife", "103": "tortilla ends",
    "106": "tortilla, floss", "117": "tortilla, floss, toothpicks", "105": "tortilla, floss",
    "108": "tortilla, floss", "102": "tortilla, floss", "109": "pinwheels, plate",
}
THRESHOLD = 1.5


def step_graph(task, descr_to_id):
    """Task graph on global step ids: {step_id: set of step ids reachable from it}."""
    g = json.load(open(ANN / "task_graphs" / f"{task}.json"))
    node_step = {n: descr_to_id.get(d) for n, d in g["steps"].items()}  # START / END map to None
    nxt = defaultdict(set)
    for a, b in g["edges"]:
        sa, sb = node_step[str(a)], node_step[str(b)]
        if sa and sb and sa != sb:
            nxt[sa].add(sb)
    reach = {}
    for s in set(node_step.values()) - {None}:
        seen, todo = set(), [s]
        while todo:
            for t in nxt[todo.pop()]:
                if t not in seen:
                    seen.add(t)
                    todo.append(t)
        reach[s] = seen
    return reach


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="pinwheels")
    ap.add_argument("--activity", type=int, default=10)
    ap.add_argument("--tags", default="labels/mistake_tags.csv")
    ap.add_argument("--out", default="labels/later_step_durations.csv")
    args = ap.parse_args()

    descr = json.load(open(ANN / "annotation_json/step_idx_description.json"))
    descr_to_id = {v: k for k, v in descr.items()}
    reach = step_graph(args.task, descr_to_id)
    steps = json.load(open(ANN / "annotation_json/complete_step_annotations.json"))
    normal = {r for v in json.load(open(ANN / "data_splits/recordings_data_split_normal.json")).values() for r in v}

    # each recording's steps with occurrence numbers (the clip names of extract_clips.py)
    recs = {}
    for rid, rec in steps.items():
        if rec["activity_id"] != args.activity:
            continue
        occ, lst = defaultdict(int), []
        for st in rec["steps"]:
            sid = str(st["step_id"])
            occ[sid] += 1
            lst.append(dict(step=sid, occ=occ[sid], start=st["start_time"], end=st["end_time"],
                            clip=f"{rid}_step{sid}_{occ[sid]}.mp4"))
        recs[rid] = lst
    durs = defaultdict(list)
    for rid in recs.keys() & normal:
        for st in recs[rid]:
            if st["start"] >= 0:
                durs[st["step"]].append(st["end"] - st["start"])
    med = {s: median(v) for s, v in durs.items()}
    print(f"normal recordings: {sorted(recs.keys() & normal)}")

    out = []
    for r in csv.DictReader(open(args.tags)):
        rid = r["video_id"]
        me = next(st for st in recs[rid] if st["clip"] == r["clip"])
        down = reach[me["step"]]
        for st in recs[rid]:
            later_same = st["step"] == me["step"] and st["occ"] > me["occ"]
            if st["start"] < 0 or st["start"] < me["start"] or not (st["step"] in down or later_same):
                continue
            d, m = st["end"] - st["start"], med.get(st["step"])
            ratio = d / m if m else float("nan")
            out.append(dict(clip=r["clip"], later_clip=st["clip"], later_step=st["step"], objects=OBJECTS.get(st["step"], ""),
                            duration=f"{d:.1f}", normal_median=f"{m:.1f}" if m else "", ratio=f"{ratio:.2f}",
                            flag=int(ratio >= THRESHOLD)))
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    flagged = sum(o["flag"] for o in out)
    print(f"{len(out)} downstream step occurrences for {len({o['clip'] for o in out})} mistakes; "
          f"{flagged} at >= {THRESHOLD}x the normal median -> {args.out}")


if __name__ == "__main__":
    main()
