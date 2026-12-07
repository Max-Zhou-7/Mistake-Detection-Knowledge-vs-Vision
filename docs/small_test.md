# Small test: blind list (A) vs list informed by half of the mistakes (B)

Status: design, drafted 2026-12-07, not yet approved. Nothing below has been run. No error file of activity 1 or 20
has been opened, and no video has been downloaded.

## Question

Does showing the generator real mistakes and their consequences, from some recordings of a recipe, give a
condition list that works better on other recordings of the same recipe than the blind list does?

- **Method A:** the existing blind list, `knowledge/{recipe}_conditions.yaml`, used as generated (not edited after
  Zilu's review; review verdicts are reported next to it, not merged into it).
- **Method B:** same model, decoding and output format, new prompt. Input: the task graph (as for A), plus the error
  descriptions and observed consequences from half 1 only, plus the model's general knowledge.
- **Evaluated on half 2 only**, both methods on the same recordings.

## Recipes and split

| Recipe | Recordings | Normal | Erroneous | Half 1 (normal + erroneous) | Half 2 (normal + erroneous) |
|---|---|---|---|---|---|
| Microwave Egg Sandwich (1) | 18 | 5 | 13 | 3 + 7 | 2 + 6 |
| Sauted Mushrooms (20) | 14 | 6 | 8 | 3 + 4 | 3 + 4 |

- Normal ids come from `data_splits/recordings_data_split_normal.json`. All ids come from
  `metadata/video_information.csv`. Neither is an error file.
- Split per recipe, stratified on normal / erroneous. Sort each group's ids, shuffle with `random.Random(0)`, and
  put the first ceil(n/2) in half 1. The script is `scripts/split_halves.py` and the output is
  `labels/small_test_split.csv` (recording_id, recipe, normal, half). Both are committed before any error file is
  opened.
- Half 1 gets the extra recording when a group is odd, so B sees as many mistakes as possible. Half 2 keeps at
  least 2 normals per recipe.
- Not stratified on dish outcome, which is unknown until the videos are watched. So half 2 may hold few failed
  dishes; the split is not redrawn to fix that.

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
recording's frames, with the evidence frame named in `note`. Claude proposes, Zilu checks. File:
`labels/small_test_judgments.csv`, with the key to methods in `labels/small_test_condition_key.csv`.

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

0. **Your review of the A lists** (`labels/subgoal_review_*.csv`, currently empty). The approved protocol says no
   error file of activity 1 or 20 is opened before it. B needs those files, so step 4 waits on the review, or on
   your explicit OK to skip it.
1. Split script and split file: commit (no error file, no video).
2. **Ask before downloading:** 360p GoPro videos of all 32 recordings, 1.20 GB + 2.05 GB = 3.25 GB, after
   `df -h /projects/MCADS`. Both halves are needed: half 1 for B's consequences, half 2 for judging.
3. Frames and `dish_ok` for all 32 recordings, before any error file is opened, so dish labels aren't biased by
   knowing the mistakes.
4. Extract half-1 errors (only half 1) into `knowledge/{recipe}_half1_errors.yaml`.
5. B prompt dev on Pinwheels, freeze, determinism check (1 GPU job, ~1 h incl. model load).
6. B lists for both recipes: 1 GPU job; commit and tag.
7. Half-2 judgment sheet (pooled, method hidden), Claude's proposals, then Zilu's check.
8. Scores in `docs/small_test.md` (results section), plus a `docs/limitations.md` update.

## Known weaknesses

- **Tiny.** 5 normal and ≤10 erroneous half-2 recordings across two recipes. One recording changes a score by 10–50
  points.
- **The proposer isn't blind to method.** Hiding method ids helps Zilu's check, but Claude has seen both lists and
  writes B's prompt. That is why every proposal names its evidence frame and Zilu checks it.
- **Same recipe, same annotators.** Half 1 and half 2 share recipe, kitchens and some cooks (person ids repeat), so
  B's mistakes may be the very mistakes half 2 repeats. This measures within-recipe transfer, not transfer to a new
  task.
- **B gets more text.** A longer list can raise coverage and lower necessity; length is reported for that reason.
- **One split.** With a fixed seed and no repeats, a different split could change the result. A second seed is
  possible later but not planned.
