# Subgoal framework: results with list v2 (Pinwheels)

2026-12-01. List: `knowledge/pinwheels_subgoals_v2.yaml` (12 subgoals, written blind, reviewed by Zilu).
Judgments: `labels/subgoal_judgments.csv` (12 recordings x 12 subgoals = 144 rows). Mapping: the `v2_*` columns of
`labels/subgoal_breaks.csv` (the v1 columns are now prefixed `v1_`). Everything is `status=proposed`. No model was
run. Rules: `docs/subgoal_framework.md`, "Judging recordings". The v1 results are in `docs/subgoal_report.md`.

## How it was judged

- Evidence: the contact sheets (`scripts/subgoal_sheets.py`, 6 frames per step clip) and the review sheets
  (`figs/review/`; their after-clip strip runs to the finished dish and was used for `resolved_by=outcome`). The
  dataset error descriptions showed where to look but were not evidence by themselves.
- Who judged: Claude judged the 4 normal recordings. 4 subagents with the same written brief judged the 8 mistaken
  recordings, 2 each. One disagreement was harmonized by hand. For `sg_pinwheels_on_plate`, one judge read it as a
  transfer-only check, and another applied "each still closed with its spiral". The literal wording was used
  everywhere, which made 10_48 and 10_50 `not_met`.
- Hygiene subgoals are `met` when no event shows in the sampled frames. A short touch between frames would be missed.
- Clips missing from the data: steps with only an Order Error have no extracted clip (10_46 step 108; 10_47 steps
  104, 106, 117, 105, 110, 118; 10_48 steps 117, 105, 108). Those states were judged at the start of the next clip.
  10_50's step-106 clip overlaps its trim clip and shows knife trimming.

## 1. Necessity: do the 4 normal recordings meet every subgoal?

**Yes, wherever it can be judged.** No subgoal is `not_met` in any normal recording.
- 46 of 48 cases are `met` after resolution.
- 2 stay `uncertain`: `sg_jelly_layer` in 10_6 and 10_24 (resolution). The jelly is too thin or dim to see, in the
  clip and in the dish.
- 16 of 48 were uncertain from the clip alone, mostly toothpicks, trimming and slices at 360p. 14 of those were
  resolved to `met` by the outcome: the slices stay closed and intact on the plate.

## 2. Do subgoal failures line up with dish_ok?

| | dish_ok=yes (4 normal + 10_7, 10_31) | dish_ok=no (10_26, 10_42, 10_46, 10_47, 10_48, 10_50) |
|---|---|---|
| Recordings with any subgoal resolved `not_met` | 0 of 6 | 6 of 6 |
| `not_met` subgoals per recording | 0 | 4, 4, 4, 1, 4, 5 |
| An end-of-video explicit subgoal `not_met` (`sg_whole_roll_sliced` or `sg_pinwheels_on_plate`) | 0 | 6 |

The split is perfect, unlike v1, where 10_7 and 10_31 failed sg_roll_closed because of small leaks. Two caveats:
- **Partly circular.** The end-of-video subgoals were judged from the same dish frames that set dish_ok.
- **Missing steps carry part of it.** Several `not_met` come from missing steps, which have no mistake row:
  - 10_26 and 10_50: `sg_nut_butter_layer`
  - 10_42: `sg_roll_held_closed`
  - 10_48: `sg_whole_roll_sliced`

`not_met` per subgoal across the 12 recordings:

| Subgoal | not_met |
|---|---|
| sg_pinwheels_on_plate | 5 |
| sg_nut_butter_layer | 4 |
| sg_clean_slices | 4 |
| sg_roll_held_closed | 3 |
| sg_whole_roll_sliced | 2 |
| sg_jelly_layer | 1 |
| sg_jelly_jar_kept_clean | 1 |
| sg_closed_log | 1 |
| sg_ends_trimmed | 1 |
| the other 3 | 0 |

## 3. Dataset mistakes that break a subgoal: v2 vs v1

| | v2 | v1 |
|---|---|---|
| breaks (yes) | 10 | 20 |
| uncertain (v1: cant_tell) | 20 | 11 |
| none (no) | 37 | 36 |

- **Clear breaks halve (20 to 10).** The good-enough lines turn the three filling leaks (rows 1, 19, 47) into `no`.
  The nut-butter edge, jelly coverage and trim rows move to `uncertain` or `no`. The 10 v2 breaks:
  - 10_26: row 6, toothpicks bunched, slices unroll
  - 10_42: row 28, forced leak
  - 10_46: row 36, nut butter to the rim; row 37, soiled knife into the jelly jar; row 38, jelly on the bare side
  - 10_47: row 49, served in a cup
  - 10_48: row 53, dairy butter; row 58, floss along the roll
  - 10_50: row 65, trimmed too much; row 66, irregular knife cuts
- **The 14 mistakes in good-dish recordings (10_7, 10_31) all break nothing in v2.** In v1, 2 broke a subgoal
  (the leaks).
- **Half of the 20 `uncertain` are attribution, not perception.** The subgoal clearly fails, but two mistakes could
  each explain it, and the mapping can't say which. These are the cutting rows: 10_26 scissors (8-11), 10_42 knife
  (31-34) and 10_50 (64, 67), each competing with missing or badly placed toothpicks. The other 10 are borderline or
  resolution cases (rows 5, 7, 27, 35, 42, 44, 46, 54, 57, 59).
- **Moved from v1 `none` to v2 `uncertain`:** the 10_42 knife rows (31-34) and 10_50 row 67. In v1 the knife was
  ruled out as the cause; in v2 the judges couldn't separate it from the missing toothpicks. This is a judgment
  difference between annotators, not a wording change.
- **6 rows that broke a subgoal or were cant_tell in v1 are `no` in v2:**
  - the leaks (rows 1, 19, 47);
  - the slack floss that cut nothing (row 30);
  - the hand-torn ends (row 40);
  - jelly to the rim when it goes on first (row 52).

## 4. How many cases stay uncertain (the would-need-to-ask rate)

| | clip only | after resolving from the outcome |
|---|---|---|
| All 144 recording x subgoal cases | 48 uncertain (33%): 35 resolution, 13 borderline | **15 uncertain (10%)**: 9 resolution, 6 borderline |
| Normal recordings (48 cases) | 16 | 2 |
| Mistaken recordings (96 cases) | 32 | 13 |
| Recordings with at least one uncertain | 12 of 12 | 8 of 12 |

- **Online (no outcome yet):** an assistant would face about 4 uncertain subgoals per recording, and 1 in 3 cases
  overall. The most common are `sg_roll_held_closed` (11 of 12 recordings) and `sg_clean_slices` (10): thin
  toothpicks and small slice faces.
- **Offline:** about 1 in 10 cases stays open. The 15 that stay open:

| Reason | Cases |
|---|---|
| resolution | jelly in 10_6 and 10_24; counter cleanliness in 10_46 (2 subgoals); slices in 10_46; toothpicks and trim in 10_48; hands in 10_48 and 10_50 |
| borderline | leak or smear in 10_26 and 10_46; trim in 10_26; nut butter rim and jelly lump in 10_42; reversed jelly order in 10_47 |

## Wording problems the judges hit (for Zilu)

1. **Overlapping subgoals.** `sg_pinwheels_on_plate` ("each still closed with its spiral") overlaps
   `sg_clean_slices` and `sg_roll_held_closed`. Unrolled slices fail all three. Either make the plate subgoal
   transfer-only, or accept the double count.
2. **`sg_jelly_layer` when the nut butter is missing or comes second** (10_26, 10_47, 10_48, 10_50). "On top of the
   nut butter" has nothing to refer to, or conflicts with the rule that a different order is fine. The judges went
   by area and function, but not consistently: 10_47 was left uncertain, 10_48 was judged met.
3. **`sg_closed_log` covers only filling "squeezed out",** not filling left smeared outside the log (10_46).
4. **Hygiene edge cases.** It isn't clear whether pushing a bin lid open counts as touching the bin, or whether
   stroking a knife blade with the fingers counts as a bare-finger wipe.
5. **`sg_ends_trimmed`** has no reference for "far more than the ragged end". `sg_tortilla_flat_on_clean_surface`
   doesn't say whether toasting or heating the tortilla first matters (judged met).
6. **A step that continues inside another step's clip** (10_31: slicing goes on during plating). The step-tied
   clip judgment would give not_met, so it was judged borderline and resolved from the outcome.
