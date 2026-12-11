# Small test: blind list (A) vs list informed by half of the mistakes (B)

Status: approved by Zilu 2026-12-07 with three changes: the A-list review is skipped (A is scored as generated), the
halves are split by person, and the 32 videos may be downloaded after a free-space check.

## Two-fold version (Zilu, 2026-12-07; replaces "Evaluation on half 2" where they differ)

Half 2 has only 3 failed dishes (1_136, 20_26, 20_32), too few to compare, so the test is run in both directions:

| Fold | B learns from | B list | Evaluated on |
|---|---|---|---|
| 1 | half 1 errors + half 1 dish outcomes | `knowledge/<recipe>_conditions_b_fromhalf1.yaml` | half 2 (14 recordings) |
| 2 | half 2 errors + half 2 dish outcomes | `knowledge/<recipe>_conditions_b_fromhalf2.yaml` | half 1 (18 recordings) |

- **A** (the blind list) is judged on all 32 recordings. **B** is scored as the pair: each recording is judged
  against the B list that did not see it. Necessity and coverage are reported over all 32 recordings: 11 normal
  recordings, and 5 failed dishes (1_28, 1_143, 1_136, 20_26, 20_32; 20_47 is `cant_tell` and left out).
  Per-fold numbers are shown too. Length: A's count, and B's count per fold.
- **Same frozen B prompt, model and decoding for both folds**, generated in one job.
- **Dish labels stay fixed.** `labels/small_test_outcomes.csv` (all 32) was committed in 53c3c39 before any error
  text of either test recipe was opened, so it is fixed before either fold's error text is used. It is not edited
  after that (the browning check below may correct it only if Zilu decides so, and any change is logged).
- **Judges: one fresh subagent per fold (Zilu, 2026-12-07).** This session judges neither fold: it has read the
  half-1 error text, the dish labels and its own notes on the recordings. Each fold is judged by its own fresh
  subagent (a new agent, not a fork of this conversation), with the same inputs and restrictions:
  - Gets only: the step frame sheets of its fold's recordings (`figs/small_test/steps/<recording>_<n>.jpg`),
    `labels/small_test_step_times.csv` (times and step texts, no error fields), its fold's sheet
    `labels/small_test_judgments_fold<f>.csv` (condition text, `when`, `good_enough`, no method) and the judging
    rules (below and in the brief).
  - Told not to open: any error or annotation file (`external/`), any `*_mistakes.txt`, any prompt in `prompts/`,
    the condition keys, `labels/small_test_outcomes.csv` or other dish/outcome files, the other `figs/small_test/`
    folders, `results/`, `knowledge/`, and the rest of `docs/` and `labels/`.
  - Its judgments are committed as they come back; this session does not edit them. Zilu checks them.
- **Order:**
  1. Half-2 error text is extracted by script into `knowledge/<recipe>_half2_mistakes.txt` and goes only to the
     model. This session does not print or read it, nor the fold-2 B lists (it only copies them into place).
  2. B is generated for both folds in one job; the lists are copied to
     `knowledge/<recipe>_conditions_b_fromhalf<h>.yaml` and both fold sheets are made.
  3. Fold 1 (half 2) and fold 2 (half 1) are judged, each by its own subagent, and committed.
- Every judgment names its evidence frame so Zilu can check it.
- **Browning check (Zilu, 2026-12-07):** 20_26 `no`, 20_32 `no`, 20_47 `cant_tell` agreed; 20_39 changed from `yes`
  to `cant_tell`. These four rows are `checked` in `labels/small_test_outcomes.csv`. This was before any B list was
  generated, and `knowledge/sautedmushrooms_half1_mistakes.txt` was rebuilt so B's input carries the new outcome.
  The coverage pool is unchanged (20_39 was not a failed dish); 20_39 and 20_47 are left out of coverage.

## Question

Does showing the generator real mistakes and their consequences, from some recordings of a recipe, give a
condition list that works better on other recordings of the same recipe than the blind list does?

- **Method A:** the existing blind list, `knowledge/{recipe}_conditions.yaml`, used as generated (not edited after
  Zilu's review; review verdicts are reported next to it, not merged into it).
- **Method B:** same model, decoding and output format, new prompt. Input: the task graph (as for A), plus the error
  descriptions and observed consequences from half 1 only, plus the model's general knowledge.
- **Evaluated on half 2 only**, both methods on the same recordings.

## Recipes and split

**Split by person (Zilu, 2026-12-07):** `metadata/video_information.csv` records each recording's `person_id`, so the
halves are split by cook and no cook is in both halves. `scripts/split_halves.py` (seed 0) scores every split of the
recipe's cooks into two groups by |normal difference| + |erroneous difference| (each half needs at least one normal),
picks among the best with `random.Random(0)`, and makes half 1 the side with more erroneous recordings (B learns from
it). Normal ids come from `data_splits/recordings_data_split_normal.json`. No error file is used. Output:
`labels/small_test_split.csv`.

| Recipe | Half 1 cooks | Half 1 (normal + erroneous) | Half 2 cooks | Half 2 (normal + erroneous) |
|---|---|---|---|---|
| Microwave Egg Sandwich (1) | 1, 7 | 3 + 7: 1_14 1_19 1_20 · 1_143 1_28 1_32 1_33 1_42 1_43 1_49 | 3, 6 | 2 + 6: 1_25 1_7 · 1_10 1_136 1_30 1_34 1_36 1_37 |
| Sauted Mushrooms (20) | 2, 3, 5 | 4 + 4: 20_14 20_17 20_22 20_9 · 20_39 20_44 20_47 20_48 | 4, 8 | 2 + 4: 20_16 20_19 · 20_25 20_26 20_29 20_32 |
| Pinwheels (10, dev only) | 2, 8 | 2 + 5: 10_18 10_6 · 10_26 10_31 10_42 10_50 10_7 | others | 2 + 3: 10_16 10_24 · 10_46 10_47 10_48 |

- Egg Sandwich has one best split. Mushrooms has 6 tied best splits and Pinwheels 2; the seed picked one.
- Half 2 holds 4 normal and 10 erroneous recordings across the two test recipes.
- Not stratified on dish outcome (unknown until the videos are watched); the split is not redrawn to fix that.

## What B sees

1. **Task graph.** The same step texts and edges as A (`docs/recipes/{recipe}.md`).
2. **Half-1 error descriptions.** From `error_annotations.json`: for each erroneous half-1 recording, each
   erroneous step's text, error tag(s) and the annotators' description. Field names are to be confirmed against
   the README before parsing. A script extracts only half-1 rows into `knowledge/{recipe}_half1_errors.yaml`, and
   that file is the only error text the prompt gets. The script refuses half-2 ids. Half-2 error annotations are
   not read by anyone until all half-2 judgments are done (they aren't needed: coverage uses the dish outcome).
3. **Half-1 observed consequences.** For each half-1 recording, its dish outcome (`dish_ok`, one-line `reason`,
   as in `labels/recording_outcomes.csv`), judged from the video. Recording level only; per-mistake severity
   columns are not labeled for this test.
4. **General knowledge.** The prompt says the listed mistakes are examples from other cooks, that the list must
   still cover the whole task, and that the model may use general cooking and food-safety knowledge.

B keeps rules A–G of prompt v3: function wording, no measurements, essential, complete, safety, visible, one
thing. Timing and temperature errors must therefore become functional conditions ("the egg is set throughout"),
not times. Mistakes stay examples: B is told not to write one condition per listed mistake.

## B prompt: develop on Pinwheels, then freeze

- Draft `prompts/subgoal_generator_b_v1.txt` (task-generic, same placeholders as v3 plus `{mistakes}`).
- Dev on Pinwheels: split its recordings with the same script and seed, and feed its half-1 errors (already open,
  dev data) and outcomes (`labels/recording_outcomes.csv`).
- At most 3 versions, chosen by the rule checks (`scripts/check_subgoal_list.py`) and by eye, as for A. Then
  freeze it: git tag `subgoal-b-frozen`, plus a determinism check (rerun gives byte-identical raw output).
- **Frozen (2026-12-07): v1, after one dev run** (job 12463701, `results/subgoal_gen_bdev_12463701`): 8 conditions,
  rule problems 0. By eye: it turns the dev mistakes into food-state conditions (filling contained, ends trimmed,
  tortilla on a board) plus safety conditions, without one condition per mistake. One flaw kept: `clean_cutting`
  requires cutting "with floss" although cook R3 cut with a knife and the dish was fine, against the prompt's
  guidance. Not revised, to avoid tuning the prompt to one dev list. The determinism rerun runs in the same job as
  the test lists (`slurm/small_test_b_lists.sbatch`).
- Run once on both test recipes. Commit, and tag `subgoal-b-test-lists`. Never revised. A parse failure gets only
  the quote-only recovery (`scripts/quote_yaml_values.py`) and is reported as a format failure.
- Generation goes through `scripts/generate_subgoals.py`, extended with a `--mistakes` input, on one A100 via
  sbatch.

## Evaluation on half 2

**Dish labels first.** `dish_ok` (yes / no / cant_tell) for every half-2 recording, against that recipe's normal
recordings. Half-2 normals are `yes` by definition, so the dish variation comes from all normals, including
half 1. This is done before any half-2 condition is judged.

**Judgment sheet.** One row per (half-2 recording, condition), with A's and B's conditions pooled. Ids are renamed
to c01, c02… in a shuffled order (seed 0), so the sheet doesn't show which method a condition came from. Duplicates
across methods are judged once and mapped back. Each row is judged `met` / `not_met` / `uncertain` from the
recording's frames, with the evidence frame named in `note`. A fresh subagent proposes (see the two-fold section),
Zilu checks. Files: `labels/small_test_judgments_fold<f>.csv`, keys in `labels/small_test_condition_key_fold<f>.csv`.

**Scores, per recipe and pooled, per method:**

| Score | Definition | Shown as |
|---|---|---|
| Necessity | normal half-2 recordings that meet every condition | k / n, plus the conditions each normal breaks |
| Coverage | half-2 recordings with `dish_ok=no` that break at least one condition | k / n, plus which conditions |
| Length | number of conditions | count |

- `uncertain` is reported as a range: the score with uncertain counted as met, and as not met.
- `dish_ok=cant_tell` recordings are left out of coverage and listed.
- Secondary, reported but not a main score: half-2 erroneous recordings with `dish_ok=yes` that still break a
  condition (flags on deviations the dish survived).
- No significance test: half 2 has 5 normals and at most 10 failed dishes in all. This is a small test, and the
  results are counts with their recordings named.

## Order of work and what needs your OK

0. Review of the A lists: skipped by Zilu (recorded in the plan and in limitations).
1. Split script and split file: commit (no error file, no video).
2. **Ask before downloading:** 360p GoPro videos of all 32 recordings, 1.20 GB + 2.05 GB = 3.25 GB, after
   `df -h /projects/MCADS`. Both halves are needed: half 1 for B's consequences, half 2 for judging.
3. Frames and `dish_ok` for all 32 recordings, before any error file is opened, so dish labels aren't biased by
   knowing the mistakes.
4. Extract half-1 errors (only half 1) into `knowledge/{recipe}_half1_errors.yaml`.
5. B prompt dev on Pinwheels, freeze, determinism check (1 GPU job, ~1 h incl. model load).
6. B lists for both recipes: 1 GPU job; commit and tag.
7. Judgment sheets for both folds (pooled, method hidden); one fresh subagent per fold proposes, then Zilu checks.
8. Scores in `docs/small_test.md` (results section), plus a `docs/limitations.md` update.

## Known weaknesses

- **Tiny.** 5 normal and ≤10 erroneous half-2 recordings across two recipes. One recording changes a score by 10–50
  points.
- **The judges are LLM subagents.** They don't see methods, error text or dish labels, but they are the same
  model family that wrote B's prompt. That is why every judgment names its evidence frame and Zilu checks it.
- **Same recipe, same annotators.** Half 1 and half 2 share recipe, kitchens and annotators (not cooks: the split is
  by person), so B's mistakes may still be the kinds of mistakes half 2 repeats. This measures within-recipe transfer, not transfer to a new
  task.
- **B gets more text.** A longer list can raise coverage and lower necessity; length is reported for that reason.
- **One split.** With a fixed seed and no repeats, a different split could change the result. A second seed is
  possible later but not planned.

## Results (2026-12-10; judgments `proposed`, not yet checked by Zilu)

Judged by two fresh subagents (fold 1: half 2, 236 rows; fold 2: half 1, 324 rows), committed unedited. Full
per-recording table: `docs/small_test_results_raw.md` (`scripts/score_small_test.py`). Ranges: uncertain counted as
met / as not met.

| Method | Necessity (11 normals) | Coverage (5 failed dishes) | Fine-dish erroneous flagged (14) | Length (fold 1 / fold 2) |
|---|---|---|---|---|
| A | 10-0 | 4-5 | 5-13 | 18 / 18 |
| B | 11-1 | 4-5 | 6-13 | 17 / 19 |

- **No clear difference.** Within the uncertainty ranges the two methods tie on both scores. Uncertain judgments
  dominate necessity: every normal recording has at least one uncertain condition under both methods.
- **Necessity, clear breaks:** A's `cheese_melted` is not met in normal 1_25 (cheese strands still distinct); B has
  no clear break on any normal.
- **Coverage, clear breaks:** both methods clearly catch 1_136, 1_143, 20_26 and 20_32; neither clearly catches
  1_28 (only `cheese_melted`, uncertain): its dish failed for an oversized flat egg overhanging the muffin, and
  neither list has a condition on the egg's size or shape.
- **Does the break touch the failed part?** (not part of the coverage score, by eye from the table) 20_26 and 20_32
  failed for pale, unbrowned mushrooms. A's clear breaks include `mushrooms_cooked_safe`; B's clear breaks are
  `shallot_cooked`/`vinegar_incorporated` and `dish_seasoned`, while its `mushrooms_cooked` is only uncertain. So
  under a stricter "touches the failure" coverage, B would score lower on Mushrooms.
- **Flags on fine dishes:** A's order conditions (`vinegar_added_after_cooking`, `garlic_added_before_seasoning`)
  flag 20_29, 20_44 and 20_48; B's `mushrooms_sliced` flags 20_44 and 20_48, and B's `ramekin_coated` flags 1_30
  and 1_34 (no cooking spray), all with dishes labelled fine.
- **Rule check:** B fold 1 Egg Sandwich has 2 number-word problems (`sandwich_closed`); not revised.
- **Judge notes:** fold 1 used `resolved_by=earlier_frames` (not in the vocabulary) in 10 Egg Sandwich `when: end`
  rows; fold 2 left such rows uncertain from the final step only. This judge difference makes Egg Sandwich
  uncertain counts differ by fold. Both judges ran one `git status` against the brief (one was blocked; the other
  showed only its own sheet as changed).

## Rescore (Zilu, 2026-12-11; no new generation)

Changes: (1) necessity over every fine dish (dish_ok=yes, normal or not), listing the conditions that fail on fine
dishes; (2) **explained coverage**: a failed dish counts only if a broken condition explains its recorded failure
reason; (3) `resolved_by=earlier_frames` is allowed (`docs/subgoal_framework.md`), and a fresh subagent applied it
to fold 2's 47 `when: end` rows with an uncertain clip judgment (17 changed: 4 met, 13 borderline; 30 unchanged).
Fold 1's judge had already used it (10 of its 56 such rows); those 56 rows were not re-examined.

Explanation judgments: `labels/small_test_explains.csv`, one row per failed dish x condition of its fold (85 rows),
by another fresh subagent that saw only the failure reason and the condition text (no frames, no judgments, no
methods): `yes` if the condition, not met, would account for the failure or a clear part of it. Yes per dish: 1_28 0
(no condition on the egg's size or shape), 1_136 4, 1_143 3, 20_26 2, 20_32 2 (the browning conditions).

Scores (`scripts/score_small_test.py --rescore`, full tables in `docs/small_test_rescore_raw.md`). 25 fine dishes
(11 normal + 14 erroneous), 5 failed dishes; 20_39 and 20_47 (`cant_tell`) are in neither. Ranges: uncertain counted
as met / as not met.

| Method | Necessity, fine dishes (25) | of which normal (11) | Explained coverage (5) | Length (fold 1 / fold 2) |
|---|---|---|---|---|
| A | 19-1 | 10-0 | 4 | 18 / 18 |
| B | 19-4 | 11-2 | 2-4 | 17 / 19 |

- **Necessity:** same upper bound (19 of 25 fine dishes meet every condition when uncertain counts as met); B has
  fewer uncertain judgments on fine dishes. Clear failures on fine dishes:
  - A (6 dishes): `garlic_added_before_seasoning` and `vinegar_added_after_cooking` (20_29, 20_44, 20_48), `salsa_present`
    (1_33), `cheese_melted` (normal 1_25), `egg_over_lettuce` (1_36), `all_ingredients_present` (20_29),
    `mushrooms_prepared_correctly` (20_44), `shallot_and_garlic_prepared` (20_48).
  - B (6 dishes): `ramekin_coated` (1_30, 1_34), `mushrooms_sliced` (20_44, 20_48), `egg_position` (1_36),
    `shallot_cooked` (20_29).
  - Most uncertain-only failures come from conditions the frames can't show: A's `oil_heated`, `cheese_melted`,
    `salsa_present`; B's `garlic_cooked`, `dish_seasoned`, `shallot_cooked`, `cheese_melted`.
- **Explained coverage:** A clearly catches 4 of 5 (1_136, 1_143, 20_26, 20_32). B clearly catches 2 (1_136, 1_143);
  for 20_26 and 20_32 its only explaining condition (`mushrooms_cooked`) is uncertain, so 2-4. Neither catches 1_28.
- **Reading:** on these 32 recordings, A's blind list is at least as good as B on explained coverage and equal on
  necessity's upper bound; B's lists are not better for having seen the other half's mistakes. Judgments are all
  `proposed`, and 1_28's dish label is under Zilu's check (`figs/small_test/1_28_check.jpg`).
