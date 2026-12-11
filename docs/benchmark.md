# Benchmark for essential-condition prediction (design, for Zilu's review)

Status: draft 2026-12-11, not approved. Nothing below has been run, downloaded or generated.

## 1. The pipeline this benchmark measures

```
goal + recipe text
   │
   ▼
Step 1. Find the essential conditions          ← this benchmark
   list of (condition, when, good_enough): what must be true, after which step, and how good is good enough
   │
   ▼
Step 2. Check each condition in the video      (later benchmark)
   at its `when`, from the recording: met / not met / uncertain (uncertain → ask the person, or wait and see)
   │
   ▼
Output: timely warnings about what matters
   a warning only when an essential condition fails, naming that condition, early enough to fix it
```

Step 1 decides what the assistant warns about. A list that is too long warns about harmless deviations (a spoon
instead of a butter knife); a list that is too short stays silent when the dish is ruined. The benchmark scores a
step-1 list by asking those two questions on real recordings, with conditions checked by careful judges from frames
(not by a VLM), so the score measures the list and not a detector's eyesight. Step 2 is benchmarked later, on the
same labels.

Versions to compare: **A** (blind list from the recipe), **B** (recipe + the other half's mistakes and their dish
outcomes), **C** (a list filtered by fine dishes), plus two reference baselines (section 7).

## 2. Recipes

Six CaptainCook4D recipes. Pinwheels is the dev recipe; the other five are test recipes. The three new ones are
chosen by error counts only (no error description read): the recipes with the most Timing + Temperature error
steps, after the two current test recipes. Counts from `docs/captaincook4d_format.md` ("Recipes with Timing /
Temperature errors", tags deduped per step).

| Role | id | Recipe | Recordings | Normal | Erroneous | Persons | Hours | Steps | Timing + Temp. steps | 360p size |
|---|---|---|---|---|---|---|---|---|---|---|
| dev | 10 | Pinwheels | 12 | 4 | 8 | 4 | 1.9 | ~19 | 0 | on Explorer |
| test (seen) | 1 | Microwave Egg Sandwich | 18 | 5 | 13 | 4 | 2.7 | ~12 | 18 + 5 | on Explorer |
| test (seen) | 20 | Sauted Mushrooms | 14 | 6 | 8 | 5 | 4.9 | ~18 | 14 + 6 | on Explorer |
| test (new) | 16 | Scrambled Eggs | 16 | 6 | 10 | 5 | 5.8 | ~23 | 12 + 9 | 2.50 GB |
| test (new) | 2 | Dressed Up Meatballs | 16 | 6 | 10 | 4 | 5.1 | ~16 | 16 + 3 | 2.13 GB |
| test (new) | 15 | Tomato Chutney | 15 | 5 | 10 | 6 | 5.4 | ~19 | 10 + 9 | 2.33 GB |
| | | **Total** | **91** | **32** | **59** | | **25.8** | | | **6.96 GB new** |

- Selection rule: rank recipes by Timing + Temperature steps; skip Pinwheels and the two current test recipes;
  take the top three. Meatballs and Chutney tie at 19 and both fit, so no tie-break was needed. Zoodles (15) is next.
- "Seen" test recipes: Egg Sandwich and Mushrooms were studied in the small test (lists judged, failures read by
  this session), though no prompt was tuned on them. Results are reported for seen and new recipes separately, and
  pooled.
- Steps: counted from the task graphs (approximate; START/END excluded). Recordings, persons and hours from
  `metadata/video_information.csv`; normal ids from `data_splits/recordings_data_split_normal.json`.
- Why Timing/Temperature: these are errors of degree (cooking time, heat) that NEON names as the open problem and
  that a single clip often can't show. A good list should turn them into visible food states (browned, set,
  melted), so these recipes test that directly.

## 3. Per-recording labels: dish_ok and failure reason

Every recording gets `dish_ok` (yes / no / cant_tell) and, if not `yes`, a one-line failure reason, written to
`labels/benchmark_outcomes.csv` (recording_id, recipe, normal, dish_ok, reason, judge1, judge2, resolved_by,
status).

- **Reference:** a dish is `yes` if it falls within the variation of that recipe's normal dishes, `no` if it
  visibly falls outside it, `cant_tell` if the dish isn't visible enough at 360p. Normal recordings are `yes` by
  definition (as in the small test), so judges label the 59 erroneous recordings; the normal dishes are shown to
  them as the reference.
- **Two independent fresh judges** (subagents, not forks), each alone, from dish frame sheets only: the end of the
  last performed step and the end of the video, per recording, beside the same recipe's normal dishes. They see no
  error text, no annotations, no method lists, and not each other's labels.
- **Agreement rules:**
  - Same `dish_ok`, both `yes` or both `cant_tell`: accepted.
  - Both `no`: a third fresh judge writes the reason as only what both reasons name (it sees the two reasons and
    the frames). If the two reasons share nothing, it goes to Zilu.
  - Different `dish_ok`: goes to Zilu, with a side-by-side sheet (the dish, two normal dishes, both judges' labels
    and reasons), as for the browning and 1_28 checks.
- **Fixed first.** All dish labels of a recipe are committed before any error text of that recipe is used (for B),
  and never edited afterwards except by Zilu's decisions, which are logged.
- Existing labels (`labels/small_test_outcomes.csv`, `labels/recording_outcomes.csv` for Pinwheels) are not reused
  as benchmark labels; they are kept to report agreement with the new two-judge labels.

## 4. The task

- **Input:** the goal line "Make <dish> that is safe to eat." and the recipe text: the task graph's step texts and
  order edges (as in `docs/recipes/<recipe>.md`). Methods that learn (B, C) also get their training half, as
  defined in section 7.
- **Output:** a YAML list of conditions, each with `condition` (a state of the food, tools or person that must
  hold), `when` (a recipe step, or `end`), `good_enough` (the bar). Same schema and checks as now
  (`scripts/check_subgoal_list.py`).

## 5. Scores

Each score is computed per recipe, for seen and new test recipes, and pooled over the five test recipes. Pinwheels
is reported apart as dev.

| Score | Definition |
|---|---|
| **Necessity** | fine dishes (dish_ok=yes, normal or not) that meet every condition / all fine dishes; plus, per condition, the fine dishes that break it |
| **Explained coverage** | failed dishes (dish_ok=no) where at least one condition is not met **and** that condition explains the recorded failure reason / all failed dishes |
| **Length** | number of conditions (per fold for B and C) |

- **Uncertainty ranges (judgment):** every score is shown as a range, with `uncertain` counted as met and as not
  met (as in the small test).
- **Uncertainty ranges (sampling):** for pooled differences between two methods, a paired bootstrap over
  recordings (resample recordings within recipe, 10,000 draws, seed 0), reported as a 95% interval, computed at
  each end of the judgment range. With five recipes and about 30 failed dishes this is a rough guide, not a test.
- `cant_tell` dishes are in neither score and are listed. Never report one score alone: "every recipe step as
  written" is expected to score high on coverage and low on necessity, and an empty list the reverse.
- **Explains:** one row per failed dish x condition (the pool of every method's conditions for that recording), by
  a fresh text-only judge that sees the failure reason and the condition, but no frames, no judgments and no
  method (as `labels/small_test_explains.csv`). `yes` if the condition, not met, would account for the failure or a
  clear part of it.

## 6. Judging protocol (fixed; reuses the small-test rules)

- **Per row:** one (recording, condition) pair, judged from step frame sheets (6 frames per performed step, 360p)
  and step times without error fields (`labels/<bench>_step_times.csv`).
- **Values:** `met` (clearly within good_enough), `not_met` (clearly outside), `uncertain` with reason `borderline`
  or `resolution`.
- **Two judgments:** clip (frames of the `when` step; for `end`, the final step; for whole-process conditions, all
  frames) and resolved (`outcome` from later frames, `earlier_frames` for `when: end` rows from earlier frames that
  clearly show the state and nothing later changes it, else `none`).
- **Missing steps:** if what the condition needs never happens, `not_met`; if it can't be told, `uncertain`.
- **Hygiene/safety:** `met` with "no event in sampled frames" if nothing is seen.
- **Pooled and blind:** per recipe and fold, all methods' conditions are pooled, shuffled (seed 0) and renamed
  c01, c02, ...; identical wordings are judged once and mapped back. The key to methods is never shown to judges.
- **Judges:** fresh subagents, one per (recipe, fold) batch, with the same brief: may open only their sheet, the
  step times and their recordings' step sheets; no error or annotation files, no `*_mistakes.txt`, prompts, keys,
  dish labels, `docs/`, other `labels/`, no git. Their output is committed unedited. This session never judges.
- **Every `when: end` row with an uncertain clip judgment gets the `earlier_frames` pass** in the same judge run,
  in both folds (the small test applied it unevenly; see `docs/limitations.md`).
- **Agreement check:** a second fresh judge redoes a random 10% of rows (seed 0); agreement and Cohen's kappa on
  resolved judgments are reported. If kappa < 0.6, the protocol is revisited before any score is reported.
- **Zilu's check:** every `not_met` on a normal recording, every judgment that decides an explained-coverage catch
  (a broken condition with explains=yes), every `explains=yes`, and a random 5% of the rest. Status goes
  `proposed` → `checked`.

## 7. Methods and baselines

All generated lists use Qwen/Qwen3-14B at revision 40c069824f42..., greedy, thinking off, seed 0, one A100. No
prompt is revised on test recipes. Every list is generated once, tagged, and never edited; a parse failure gets
only the quote-only recovery and is reported.

| Method | Input | How | Status |
|---|---|---|---|
| **A** | goal + recipe | `prompts/subgoal_generator_v3.txt` (tag `subgoal-gen-frozen`) | exists for Pinwheels, Egg, Mushrooms; generate for the 3 new recipes |
| **B** | goal + recipe + the other half's mistakes (error text, scripted) and dish outcomes (benchmark labels) | `prompts/subgoal_generator_b_v1.txt` (tag `subgoal-b-frozen`), two folds | regenerate for all 5 test recipes, since its input now uses benchmark dish labels |
| **C** | a candidate pool + the training half's fine dishes | drop every candidate condition that is `not_met` on any fine dish of the training half (uncertain counts as met); two folds | no generation: uses judgments already made for scoring |
| **NEON-style** | goal + recipe | per step, requirements as (role, value) pairs, roles Action, Object, Instrument, Manner, Destination, Invariant; each becomes a condition "the <role> is <value>", when = that step, good_enough = "as stated" | new prompt `prompts/neon_requirements_v1.txt`, dev on Pinwheels only; an approximation (NEON's schema and prompt are in its supplement, which we don't have) |
| **Every step as written** | recipe | each step text is a condition, when = that step, good_enough = "done as the step says" | no model; script |

- **Folds:** split each recipe's recordings by person into two halves (balanced normal / erroneous, seed 0, as
  `scripts/split_halves.py`). B and C learn from one half and are scored on the other; every recording is scored
  once, by the list that didn't see it.
- **C's candidate pool (open question 1):** recommended pool = A ∪ NEON-style ∪ every step (all built from the
  recipe only). Because every recording is judged against these lists anyway, C costs no extra judging or GPU: its
  filter for fold 1 uses the half-1 judgments, and its score on half 2 uses the half-2 judgments. C(A), the filter
  applied to A alone, is reported too.
- **Dev on Pinwheels:** NEON-style prompt (at most 3 versions) and the judging brief are tried on Pinwheels only.
  B is already frozen.

## 8. Effort, sizes and GPU time

**Videos.** 3 new recipes, 47 recordings, GoPro 360p: 6.96 GB (2.50 + 2.13 + 2.33). Explorer has 19 TB free on
/projects; the 44 videos already there take 3.9 GB. Download job as for the small test. **Ask first.**

**CPU jobs (short partition).** Step frame sheets and dish sheets for 91 recordings (about 1 h); end frames.

**GPU (A100).** Measured: one B list on Pinwheels took 2 min 38 s with model load; the determinism rerun + four test
lists took 6 min 32 s. Needed: A ×3, B ×10 (5 recipes × 2 folds), NEON-style 6 recipes (one call per step, ~107
calls) + up to 3 dev versions, plus determinism reruns: about 1 GPU-hour in 2 to 3 jobs (queue waits have been
hours).

**Judge effort (subagents).**

| Item | Rows / units | Basis | Estimate |
|---|---|---|---|
| Dish labels | 59 recordings × 2 judges + merges | small test: dish sheets, 1 row per recording | ~1-2 M tokens |
| Condition judgments | ~6,000-13,000 rows (91 recordings × ~70-140 pooled conditions; NEON-style is ~60% of rows) | small test: ~1,000 tokens per row (236 rows ≈ 250 k, 324 rows ≈ 330 k) | ~6-13 M tokens, ~25-40 judge runs (one run handles ~300 rows) |
| `earlier_frames` pass | inside the judge runs | | — |
| Agreement re-judge | 10% of rows | | ~0.6-1.3 M tokens |
| Explains | ~25-35 failed dishes × ~100 pooled conditions ≈ 3,000 rows, text only | small test: 85 rows ≈ 57 k | ~2 M tokens |

**Zilu's effort.**

| Item | Estimate |
|---|---|
| Dish-label disagreements (guess 15-25% of 59 → 9-15 recordings, ~3 min each with a side-by-side sheet) | ~0.5-1 h |
| Condition checks (not_met on normals, deciding catches, explains=yes, 5% sample → ~400-700 rows at ~30 s) | ~3-6 h |
| Review of this design, the NEON-style prompt on Pinwheels, the results | ~2 h |

The biggest cost driver is NEON-style rows. If that is too much, open question 3 offers a cheaper option.

## 9. Order of work and what needs your OK

1. **This design: your review.** (Now.)
2. Split all six recipes by person (no error file). Commit.
3. **Ask before downloading** the 47 new recordings (6.96 GB), after `df -h /projects/MCADS`.
4. Frame sheets (dish, steps) for all 91 recordings.
5. Dish labels by two fresh judges per recording; merges; disagreements to you. Commit before any error text of
   the new recipes is used.
6. Extract B's inputs by script (error text never printed or read by this session).
7. NEON-style prompt dev on Pinwheels; freeze. Generation job: A (3 new), B (10), NEON-style (6), determinism
   reruns. Every-step lists by script. Commit and tag `benchmark-lists`.
8. Pooled sheets per (recipe, fold); fresh judges; agreement re-judge; commit unedited.
9. Explains sheet; fresh text-only judge; commit.
10. C by filter (script); scores (`scripts/score_benchmark.py`, extending `score_small_test.py --rescore`); your
    checks; results in this file; `docs/limitations.md` update.

## 10. Open questions for you

1. **C's candidate pool:** A ∪ NEON-style ∪ every step (recommended, free), or A alone, or include B?
2. **Seen test recipes:** keep Egg Sandwich and Mushrooms in the pooled score (recommended, reported apart too),
   or score only the three new recipes?
3. **NEON-style cost:** judge all its rows (recommended for a fair comparison), or judge it only on a subset of
   recordings (e.g. all failed dishes and all normals), which cuts ~40% of all judging?
4. **Dish labels of normal recordings:** keep "normal = yes by definition" (recommended, as before), or have the
   judges label normals too, so a normal recording with a visibly odd dish can count as failed?

## Known weaknesses

- **Small.** 5 test recipes, ~59 erroneous recordings, perhaps 25-35 failed dishes. Per-recipe numbers move a lot
  with one recording.
- **Recipes chosen for Timing/Temperature errors.** Not representative of CaptainCook4D as a whole; chosen on
  purpose to stress errors of degree.
- **Judges are LLM subagents.** Same model family that writes the prompts. Blindness to method, error text and
  normal status, the agreement re-judge and Zilu's checks are the safeguards.
- **NEON-style is an approximation** of NEON's requirement generator (no supplement), and is used only as a list,
  not with NEON's detector.
- **Frames are a sample.** 6 frames per step at 360p: some conditions (oil hot, seasoning, doneness inside) stay
  uncertain whatever the list says; the ranges show how much.
