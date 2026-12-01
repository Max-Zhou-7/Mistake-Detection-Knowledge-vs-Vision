# Subgoal framework: first results on Pinwheels

2026-12-01. Framework: `docs/subgoal_framework.md`. Subgoal list: `knowledge/pinwheels_subgoals.yaml` (13 subgoals,
written blind and committed in 9583b9d before any error file was read). Mapping: `labels/subgoal_breaks.csv`
(67 rows, all `status=proposed`). No model was run.

Evidence used: contact sheets from `scripts/subgoal_sheets.py` (6 frames per step clip, no labels printed;
`figs/subgoal_sheets/`, not committed), the review sheets' finished-dish frames, the dataset error descriptions, and
`labels/recording_outcomes.csv`. Everything is judged at 360p by Claude and has not been reviewed.

## 1. Necessity check (4 normal recordings: 10_6, 10_16, 10_18, 10_24)

No subgoal is clearly failed in any normal recording. But several can't be confirmed at 360p, so "necessary"
is shown only for the coarse ones.

| Subgoal | 10_6 | 10_16 | 10_18 | 10_24 | Comment |
|---|---|---|---|---|---|
| sg_tortilla_ready | met | met | met | met | |
| sg_nut_butter_layer | met | met | met | cant_tell | A thin bare rim shows in 3. In 10_24 the frame is too dim to see the rim |
| sg_jelly_jar_not_contaminated | met | met | met | met | The knife is wiped (step 118) before the jelly jar in all 4 |
| sg_jelly_layer | cant_tell | cant_tell | met | cant_tell | **Flag.** Jelly is thin and hard to see. "Covers the nut-butter area" with partly met = not met may fail in normals |
| sg_roll_closed | met | met | met | met | No visible leak. A small leak would not be visible at this size |
| sg_roll_pinned | cant_tell | cant_tell | cant_tell | cant_tell | **Flag.** Toothpicks are inserted, but "one in each section" can't be read at 360p |
| sg_trim_keeps_toothpicks | cant_tell | cant_tell | cant_tell | cant_tell | **Flag.** Same reason (toothpicks too thin) |
| sg_cut_between_toothpicks | met* | met* | met* | met* | *The slices come out separate and round. The "one toothpick per slice" part can't be read |
| sg_all_slices_separated | met | met | met | met | |
| sg_pinwheels_on_plate | met | met | met | met | |
| sg_no_nonfood_left, sg_no_food_contamination, sg_no_injury | no sign of failure | same | same | same | The frames are sampled, so a short event between frames would be missed |

Side finding: the "jelly smear" on 10_18's dish in `recording_outcomes.csv` is probably the plate's printed pink
pattern. It is visible on the empty plate at the start of step 109 (t≈2.5 s). Worth correcting the reason text.

## 2. Coverage check (6 recordings with dish_ok=no)

Each bad dish is explained by at least one failed subgoal.

| Recording | Dish (recording_outcomes.csv) | Failed subgoal that explains it | From |
|---|---|---|---|
| 10_26 | loose, partly unrolled pieces, toothpicks beside them | sg_cut_between_toothpicks, sg_pinwheels_on_plate (spiral lost) | Cutting / toothpick rows are cant_tell (rows 6, 8-11). The nut-butter steps are missing (sg_nut_butter_layer) |
| 10_42 | partly unrolled, no toothpicks, jelly oozing | sg_roll_pinned, sg_roll_closed, sg_pinwheels_on_plate | Missing step 110. Leak in row 28 |
| 10_46 | few pieces on the plate, rest of the roll on the counter | sg_all_slices_separated, sg_pinwheels_on_plate, sg_cut_between_toothpicks | Row 42 (slices without a toothpick) |
| 10_47 | served in a cup | sg_pinwheels_on_plate | Row 49 |
| 10_48 | roll left in 2-3 long pieces | sg_all_slices_separated | Missing step 102 (x3). Row 58 is cant_tell |
| 10_50 | large, flat, irregular, partly unrolled pieces | sg_cut_between_toothpicks, sg_pinwheels_on_plate | Row 66. Nut-butter steps are also missing |

In 4 of the 6 recordings the explaining failure comes, at least in part, from a missing step (10_26, 10_42, 10_48,
10_50). Missing steps are outside the single-clip labels, so `subgoal_breaks.csv` alone does not cover these dishes.

## 3. The 67 labeled mistakes

| breaks a subgoal | rows |
|---|---|
| yes | 20 |
| no (a variation under the framework) | 36 |
| cant_tell | 11 |

- **By error type:** single Preparation errors (tool or surface swaps) mostly break nothing (26 of 33). Examples:
  spoon or kitchen knife instead of butter knife, plate instead of board, knife instead of floss in 10_31. Technique
  errors mostly do break one (8 of 11 single Technique rows). Measurement errors (log size, toothpick count, margin)
  are mostly cant_tell or no.
- **Subgoals broken (yes + cant_tell):** sg_cut_between_toothpicks 8, sg_roll_closed 5, sg_trim_keeps_toothpicks 4,
  sg_nut_butter_layer 4, sg_jelly_layer 4, sg_roll_pinned 3, sg_no_food_contamination 1,
  sg_jelly_jar_not_contaminated 1, sg_pinwheels_on_plate 1.
- **Against the severity labels:** 13 of the 20 "yes" rows have potential_severity=harmless. Most are filling leaks
  and edge-gap or jelly-coverage deviations: these break a subgoal *as worded* but would not ruin the dish.

## 4. Subgoal failure vs dish_ok

| | dish_ok=no (6 recordings) | dish_ok=yes (6: 4 normal + 10_7, 10_31) |
|---|---|---|
| An end-of-video explicit subgoal fails (sg_all_slices_separated / sg_pinwheels_on_plate) | 6 | 0 |
| Some explicit subgoal fails anywhere | 6 | 2 (10_7, 10_31: sg_roll_closed, a small leak) |
| Mistake rows: yes / cant_tell / no | 18 / 11 / 24 | 2 / 0 / 12 |

- End-of-video subgoals separate the dishes perfectly, **but this is partly circular**: I judged
  sg_pinwheels_on_plate and sg_all_slices_separated from the same dish frames and reason text that set dish_ok.
- Step-level failures don't line up as well. The 2 failures in good-dish recordings are both sg_roll_closed
  (a small leak, with a fine dish), and 24 mistakes in bad-dish recordings break nothing.

## Problems with the list for Zilu to decide

1. **sg_roll_closed is too strict.** "None squeezed out" turns every small leak into a mistake, including in two
   recordings whose dish is fine. A possible rewording is "the log stays closed, with filling along its whole
   length". Under that wording, rows 1, 19 and 47 would become variations.
2. **sg_nut_butter_layer and sg_jelly_layer bundle in recipe details.** "Short of the edges" and "covers the
   nut-butter area" are close to the recipe's 1/2-inch rule, which the framework says should not be a subgoal
   unless missing it breaks the dish. These clauses are behind 6 of the 20 "yes" rows.
3. **Hand hygiene is missing.** Wiping the knife with a bare hand (row 39, safety_issue=yes) and jelly left on the
   knife (row 62, "unhygienic" in the dataset) break no subgoal. sg_no_food_contamination covers only dirty surfaces
   and mouths.
4. **Is trimming essential?** sg_trim_keeps_toothpicks also requires that the ends are removed. Untrimmed ends
   (rows 7, 59) look like a cosmetic issue, not a dish failure.
5. **The toothpick subgoals can't be checked at 360p**, either in the necessity check or in the mapping (most
   cant_tell rows).
6. **Missing steps carry much of the coverage.** A per-video subgoal check would be needed to score them.

Before any of this goes into results, the list should be revised (if Zilu agrees). Then the necessity and
coverage checks should be redone, and `subgoal_breaks.csv` reviewed (status → checked).
