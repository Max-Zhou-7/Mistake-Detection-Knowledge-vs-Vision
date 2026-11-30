# CaptainCook4D annotation format (from the real files)

Source: https://github.com/CaptainCook4D/annotations, commit `a8a920a` (2024-08-06), cloned into
`external/captaincook4d_annotations/` (8.4 MB, git-ignored). Unlike EgoPER, we have the actual files, so most
claims below were checked by loading them. The repo's own `ANNOTATIONS.md` is **out of date in places** (see
"README vs real files" below); trust this doc and the files over it.

Each claim is marked:
- **[confirmed]**: checked by loading the real file.
- **[inferred]**: follows from the data, but is not stated anywhere.
- **[unknown]**: needs the videos, the paper or the authors to settle.

## Overview

| Fact | Value | Status |
|---|---|---|
| Recordings | 384 | confirmed |
| Recipes (activities) | 24, with 12 to 20 recordings each | confirmed |
| People / environments | 8 `person_id`s / 10 `environment`s | confirmed |
| Recordings with at least one error step | 220 (the other 164 are fully normal) | confirmed |
| Step segments (rows) | 5,700, of which 1,964 have errors | confirmed |
| Total video length | 94.5 h (mean 14.8 min, max 41.2 min per recording), from `metadata/video_information.csv` | confirmed |
| Step length | median 35 s, 90th percentile 118 s, min 1 s | confirmed |
| Times unit | seconds from the start of the recording video (matches durations in `video_information.csv`) | inferred |

Recording id is `"<activity_id>_<take>"`, e.g. `"1_7"`; the prefix always equals `activity_id` [confirmed].
Step ids are **global** across all recipes (350 unique ids, matching `step_idx_description.json`) [confirmed].
Step descriptions look like `"<Verb>-<instruction>"`, e.g. `"Pour-Pour 1 egg into the ramekin cup"`, with
inconsistent spaces around the dash [confirmed].

## The file to use: `annotation_json/error_annotations.json`

This is the only file with error **categories** and **descriptions**.

```
error_annotations.json                    # list, one item per recording (384)               [confirmed]
└── {
      "recording_id": "1_10",
      "activity_id": 1,                   # int                                               [confirmed]
      "is_error": bool,                   # == any step has errors (0 mismatches)             [confirmed]
      "step_annotations": [               # in the order performed                            [confirmed]
        {
          "step_id": int,                 # global step id                                    [confirmed]
          "description": str,             # recipe text for the step                          [confirmed]
          "start_time": float|int,        # seconds; -1 if the step has no segment            [confirmed]
          "end_time":   float|int,        # -1 exactly when start_time is -1                  [confirmed]
          "errors": [                     # key PRESENT ONLY on error steps (1,964)           [confirmed]
            {"tag": str, "description": str}   # tag = one of the 8 categories below          [confirmed]
          ],
          "modified_description": str     # optional (1,348 steps): what was actually done    [confirmed key]
        }, ...
      ]
    }
```

Step order and times are identical to `complete_step_annotations.json` and `step_annotations.json`
(0 mismatches) [confirmed]. So a step can be joined across files by `(recording_id, position in list)`.

### Error categories

From `error_category_idx.json` [confirmed]: Preparation 0, Measurement 1, Order 2, Timing 3, Technique 4,
Temperature 5, Missing Step 6, Other 7.

Counts of error tags (a step can carry several) [confirmed]:

| Tag | Count |
|---|---|
| Order Error | 795 |
| Technique Error | 502 |
| Preparation Error | 410 |
| Measurement Error | 331 |
| Missing Step | 285 |
| Timing Error | 177 |
| Temperature Error | 66 |
| Other | 8 |

Tags per error step: 1 tag on 1,432 steps, 2 on 458, 3 on 70, 4 on 4 [confirmed]. The most common pairs are
Order+Technique (111), Measurement+Order (79) and Order+Preparation (77). 22 steps list the same tag twice
[confirmed]; dedupe when counting steps per category.

Error steps per recipe range from 27 (Microwave French Toast) to 179 (Scrambled Eggs) [confirmed].

### Missing steps and `-1` times

- 287 steps have `start_time == end_time == -1` [confirmed].
- 281 of these carry a `Missing Step` tag. The other 6 have **no errors**, e.g. `18_3` step 195 "Top with more
  parmesan if desired": probably optional steps that were skipped without counting as an error [inferred].
- 4 `Missing Step` steps **do** have real times [confirmed]; what that means is **unknown** (check in the video).

**What this means for us:** as with EgoPER omissions, a missing step usually has no clip. `extract_clips.py` must
skip `-1` steps and handle omissions with a different unit (the gap where the step should be, or the whole video).

### Notes for the mistake tags

These are first impressions for `prelabel_tags.py`, not decisions [inferred]:
- Order Error is the most common tag, but whether a step is out of order depends on what came before, so a
  single-step clip may not show it. It may need neighbouring steps or the step list in the prompt.
- Timing and Temperature errors look like `needs_signals` candidates. Their descriptions say things like
  "Microwaved for 10 secs instead of 30 seconds".
- `modified_description` and `errors[].description` describe what went wrong in words; they are useful for
  pre-labelling tags but must **never** go into the VLM prompt.

### Were the mistakes planned? (paper, checked 2026-11-30)

Both, from the paper (Peddi et al., arXiv 2312.14556v4, HTML version, Section 3.1 "Protocol", "Error
Induction") [confirmed]. There are three strategies:
- **Disordered Steps (planned):** "Participants were given pre-prepared error scripts with missing steps and
  ordering errors."
- **Induct Error (planned):** "Participants used a web-based interface to create an error script for each
  selected recipe recording."
- **Impromptu (not scripted):** "Participants were asked to induce errors while performing the recipe." The
  paper adds that "many errors induced in this strategy were unintentional".

The Figure 1 caption says participants "induced errors that were both intentional and unintentional in nature".
The Figure 2 caption gives an example: three of four errors were intentional, and a missed Peeling step was not.

What this means for us:
- [unknown] Neither the annotation files nor the README say which strategy each recording used, or which errors
  were intentional. So we can't tell from the files whether an error was planned.
- [inferred] A later labeled mistake in the same recording may have been planned on its own rather than caused by
  an earlier one. That is why `later_trouble` does not count a later step's own labeled mistake as a failure
  caused by an earlier mistake (rows 27 and 30 in `labels/mistake_tags.csv`). The paper says only that errors
  "can have a compounding effect" (Section 5, Limitations). It never says that one error was a reaction to
  another.
- [unknown] Appendix C.1.2 (the recording app) and Appendices B.3 and B.4 were not read word for word; they may
  say more.

## Other files

| File | Content | Status |
|---|---|---|
| `annotation_json/complete_step_annotations.json` | dict `recording_id -> {recording_id, activity_id, activity_name, person_id, environment, steps:[{step_id, start_time, end_time, description, has_errors}]}`. **No error tags.** | confirmed |
| `annotation_json/step_annotations.json` | dict `recording_id -> {recording_id, steps:[...]}`, same steps as above | confirmed |
| `annotation_json/recording_id_step_idx.json` | dict `recording_id -> [step_id, ...]` in performed order, repeats kept | confirmed |
| `annotation_json/activity_idx_step_idx.json` | dict `activity_id -> [step_id, ...]`. It is **all recordings' step lists concatenated** (activity 1: 216 items, 12 unique), not the recipe's step list | confirmed |
| `annotation_json/step_idx_description.json` | dict `step_id (str) -> description` (350) | confirmed |
| `annotation_csv/error_annotations.csv` | one row per step (5,700); 8 category columns (0/1), each followed by a column **all named `error_description`** | confirmed; use the JSON instead |
| `annotation_csv/*.csv` (others) | CSV copies of the JSON files | confirmed |
| `metadata/video_information.csv` | `recording_id, environment_id, person_id, duration(min), duration(sec)` | confirmed |
| `metadata/average_segment_length.csv` | `activity_id, activity_name, average_segment_length` (no header row) | confirmed |
| `task_graphs/<recipe>.json` | `{"steps": {node_id: description}, "edges": [[a, b], ...]}` with node 0 = START. Node ids are **local** to the graph, not global step ids | confirmed |
| task graph edge direction | `[a, b]` means a comes before b (e.g. coffee: "transfer grounds" → "pour water to wet grounds") | inferred |
| `data_splits/{environment,person,recordings}_data_split_{combined,normal}.json` | `{"train": [recording_id, ...], "val": [...], "test": [...]}`. `combined` = all 384, `normal` = the 164 normal ones | confirmed |
| `data_splits/recipes_data_split_*.json` | **empty** (train/val/test all length 0) | confirmed |

## README vs real files

`ANNOTATIONS.md` in the repo disagrees with the files in these places [confirmed]:
- `complete_step_annotations.json`: README says it has `person`, `is_error` and `step_annotations` with `errors`.
  The real file has `person_id`, no `is_error`, a `steps` list, and no error tags at all.
- CSV file names: README says `activity_id_step_id_mapping.csv`; the real file is `activity_idx_step_idx.csv`.
- `average_segment_length.csv` has no header row, though the README lists column names.

## Video sizes (measured 2026-11-28, nothing downloaded)

Links come from `metadata/download_links.json` in https://github.com/CaptainCook4D/downloader (one entry per
recording, Box `shared/static` URLs). The site publishes no sizes, so each size was read from the
`Content-Range` header of a 1-byte range request [confirmed for the measured files].

| Stream | Links | Total | Per file | How measured |
|---|---|---|---|---|
| `gopro_360p` (.mp4) | 383 (none for `12_6`) | **40.9 GB** | 23 to 287 MB | every link |
| `hololens_sync_pv_video` (.mp4, 360p) | 335 | **166.6 GB** | 95 MB to 2.2 GB | every link |
| `gopro_4k` (.mp4) | 363 | **1.81 TB** | 1.1 to 13.9 GB | every link |
| HoloLens depth/AB/PV-frame zips (raw + sync, 6 kinds) | 277 to 333 each | **about 7.4 TB together** | 0.9 to 15 GB | estimate from 22 to 26 random recordings per kind |
| HoloLens pose/IMU/spatial .pkl (raw + sync) | 242 to 294 each | about 160 GB together | 1 to 440 MB | same sample |

GoPro 360p is the obvious starting point: the whole set fits in 41 GB.

## GoPro 360p videos (pilot, 2026-11-29)

From the pilot (recordings 10_6, 10_50, 10_31; frame sheets in `figs/pilot/`):
- Files are 640x360, 29.97 fps (30000/1001) [confirmed for these 3].
- The file length equals `duration(sec)` in `video_information.csv` (10_6: 328.36 s both) [confirmed for 10_6].
- The step times line up with the GoPro 360p video: all 5 clips show the labelled step (inserting toothpicks,
  toasting the tortilla on a pan, slicing with a knife) [confirmed for 5 clips; assume the same for the rest].
- Mistakes carry over between steps: 10_50 used a plate instead of a cutting board in step 115, and the plate is
  still in view in its later "Secure" clip. A clip can show an earlier step's mistake [confirmed for 1 case].
- Step boundaries are loose: the 10_6 "Place tortilla" clip (0 to 11.5 s) is mostly fetching the cutting board
  and tortilla bag [confirmed for 1 case].

## Unknown, to check later

1. Whether the HoloLens PV video uses the same time base as the GoPro one (GoPro is confirmed above).
2. Whether every GoPro 360p file matches its `duration(sec)` (checked for 1 so far).
3. What the 4 `Missing Step` steps with real times are.
4. Whether `Order Error` is attached to the moved step, the step it displaced, or both.

## Recipes with Timing / Temperature errors (searched 2026-11-29)

Pinwheels has no Timing or Temperature errors, so it cannot test `needs_signals`. Counted from
`error_annotations.json` (steps, each tag deduped per step). All 177 Timing and 65 Temperature steps have real
times (none are `-1`) [confirmed]. Sizes are GoPro 360p, measured with 1-byte range requests [confirmed].

| id | Recipe | Recordings | Timing steps | Temperature steps | Recordings with either | 360p size |
|---|---|---|---|---|---|---|
| 1 | Microwave Egg Sandwich | 18 | 18 | 5 | 11 | 1.20 GB |
| 16 | Scrambled Eggs | 16 | 12 | 9 | 7 | 2.50 GB |
| 20 | Sauted Mushrooms | 14 | 14 | 6 | 7 | 2.05 GB |
| 2 | Dressed Up Meatballs | 16 | 16 | 3 | 9 | 2.13 GB |
| 15 | Tomato Chutney | 15 | 10 | 9 | 7 | 2.33 GB |
| 18 | Zoodles | 15 | 9 | 6 | 8 | 1.58 GB |

Other recipes have 0 to 11 Timing and 0 to 4 Temperature steps; Tomato Mozzarella Salad has none of either.

Kinds of description [confirmed, examples]: microwave power ("medium instead of high"), microwave or cooking time
("5 minutes instead of 1.5 min", "1.5 minutes instead of 3"), stove heat ("high heat instead of medium"). Microwave
power and stove heat may sometimes be readable on a display or dial (then `needs_knowledge`, not `needs_signals`)
[inferred; check in the video]. Some Timing tags are not durations ("don't wait for pan to be hot") [confirmed].
