# EgoPER annotation format (from the official code)

We do not have the data yet (access is by email request). Everything below comes from reading the official code at
https://github.com/robert80203/EgoPER_official, commit `7740723` (2026-10-07). The main files are:

- `libs/datasets/egoper.py`: training loader
- `metric_vis.py`: evaluator (class `ActionSegmentationErrorDetectionEvaluator`, `omission_detection`)
- `eval_utils.py`: omission metric and task graphs
- `preprocessing/extract_frames.py`
- `configs/EgoPER/*.yaml`

Each claim is marked:
- **[confirmed]**: the code reads this key or value directly.
- **[inferred]**: follows from how the code uses it, but is not stated outright.
- **[unknown]**: has to be checked in the real file.

## annotation.json

One file for all 5 tasks.

```
annotation.json
└── "<task>"                          # "coffee" | "tea" | "oatmeal" | "pinwheels" | "quesadilla"   [confirmed]
    ├── "segments": [                 # one entry per VIDEO, despite the name                      [confirmed]
    │     {
    │       "video_id": str,          # matches lines in <task>/{training,validation,test}.txt    [confirmed]
    │       "labels": {               # parallel lists, one item per step segment                 [confirmed]
    │         "time_stamp":        [[start, end], ...],   # seconds (code multiplies by fps)      [inferred]
    │         "action":            [int|str, ...],        # step index, cast with int()           [confirmed]
    │         "action_type":       [int|str, ...],        # normal/error code, cast with int()    [confirmed]
    │         "error_description": [str, ...]             # free text                             [confirmed key]
    │       }
    │     }, ...
    │   ],
    ├── "action2idx":     {step_name: idx, ...}       # step names -> action index                [confirmed]
    └── "actiontype2idx": {type_name: idx, ...}       # error-type names -> action_type code      [confirmed]
```

### Field meanings

| Field | What the code tells us | Status |
|---|---|---|
| `action == 0` | background (no step). The loader sets `bg_idx = 0` and drops some of these during training | confirmed |
| `action == -1` | probably an **addition** (an extra step that isn't in the recipe). When drawing ground truth, the evaluator maps -1 to an added `"addition"` class | inferred |
| `action_type == 0` | normal (correct) segment. The evaluator sets `gt_error[gt_error > 0] = -1` (error) and `== 0 → 1` (normal) | confirmed |
| `action_type > 0` | some error type. The official metrics collapse all of them into one "error" label | confirmed |
| which code means which error (slip, modification, …) | stored in `actiontype2idx`, which the code reads but never spells out | **unknown** |
| `time_stamp` unit | multiplied by `fps` to get frame indices, so it is in seconds | inferred |
| segments cover the whole video | the evaluator takes video length = end of the last segment, which suggests a contiguous timeline including background | inferred |
| `error_description` | loaded but not used by any metric. It may be empty for normal segments | unknown |
| `action`/`action_type` stored as strings or ints | the code always calls `int(...)`, so either is possible | unknown |

### Omissions have no segment

An omitted step has no row in `labels`. The official code finds omissions by comparing against the task graph: `omitted = {1..N-2} − set(labels["action"])`, where nodes 0 and N-1 are artificial start and end nodes (`metric_vis.py: omission_detection`) [confirmed].

**What this means for us:** `extract_clips.py` cannot cut a clip for an omission. Omission questions need a different unit, such as the gap where the step should have happened, or the whole video.

### Steps per task

These come from the task graph (graph nodes minus start and end), and match `num_classes − 1` (minus background) in the configs:

| Task | Steps | `num_classes` (with background) |
|---|---|---|
| coffee | 15 | 16 |
| tea | 10 | 11 |
| oatmeal | 15 | 16 |
| pinwheels | 13 | 14 |
| quesadilla | 8 | 9 |

`eval_utils.py` has an older oatmeal graph with N=13. `metric_vis.py` (N=17) and the config (16) agree with each other, so trust those.

The step names are the keys of `action2idx` [confirmed]. The README says annotation.json also has step **descriptions**, but no code reads a description field, so where they are stored is **unknown**.

The README's 2025 update lists a `task_graph.txt` with the dataset, so the official step order should be in that file. Its format is **unknown**.

## Other files

| File | Format from code | Status |
|---|---|---|
| `<task>/{training,validation,test}.txt` | one `video_id` per line | confirmed |
| `<task>/trim_videos/<video_id>.mp4` | already-trimmed RGB video | confirmed |
| `<task>/frames_10fps/<video_id>/%06d.png` | from `ffmpeg -vf fps=10` | confirmed |
| `active_object.json` | list of entries with `video_id`, plus per-frame boxes (per README) | key confirmed, rest unknown |
| `trim_start_end.txt` | start and end trimmed from the raw videos | format unknown |
| `{task}_chatgpt4omini_error.txt` | LLM error descriptions. Lines look like `<name> <desc>`, and `name.split("_")` gives `_, action, _, action_type, err_idx` (that loader is for CaptainCook4D) | format inferred, not EgoPER-verified |

## Quirk in the official loader

In `egoper.py __getitem__`, `error_description = annots[1]` overwrites the real description with the action labels. The value is never used, so it doesn't matter there, but don't copy that line.

## To check once we have the file

1. Print `actiontype2idx` for each task and record the error-type → code map here.
2. Print `action2idx` for one task and check it against the step counts above.
3. Find the step descriptions (in the JSON or another file).
4. Confirm `time_stamp` is in seconds by comparing it with the video duration.
5. Confirm `action == -1` means addition, and check how `correction` is coded.
6. Look at the types and contents of `error_description` for normal and error segments.
