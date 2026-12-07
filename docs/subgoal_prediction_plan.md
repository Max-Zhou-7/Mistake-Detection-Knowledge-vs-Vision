# Plan: predicting essential subgoals for a task

Status: drafted 2026-12-04; **approved by Zilu in its minimum form on 2026-12-06**. The approved scope below
overrides the rest of this document where they differ; the rest is kept as the full design.

## Approved scope (2026-12-06)

- **Output:** a list of essential conditions per task, each with only `id`, `condition` (what must be true, worded
  by function), `when` (a step id and text, or `end`) and `good_enough`. The other v2 fields (met_when,
  not_met_examples, hard_to_see, why_essential, kind, steps_without_subgoal) are dropped.
- **Goal line:** "Make <dish> that is safe to eat." (`<dish>` = the CaptainCook4D recipe name.)
- **Test recipes:** Microwave Egg Sandwich (activity 1) and Sauted Mushrooms (activity 20).
- **Steps:** (1) freeze the prompt on Pinwheels; (2) generate both test lists blind and commit them; (3) Zilu
  reviews them before any error file of either recipe is opened; (4) necessity and coverage, judged by hand.
- **Postponed:** scoring (c) agreement with a reviewed list and (d) the NEON-style comparison, and with them the
  NEON-style requirement generator (`prompts/neon_requirements_v1.txt` is not written for now).
- Because the output fields changed, the dev check on Pinwheels uses the rule checks only (schema, no
  measurements, valid `when`, implicit hygiene/safety conditions present), plus a by-eye comparison with
  `knowledge/pinwheels_subgoals_v2.yaml` that is noted but not scored.

## 1. Goal

Given a task goal and its recipe text, output the task's essential subgoals as defined in
`docs/subgoal_framework.md`: each worded by function, with a `good_enough` line, attached to a step or to the end of
the video, and including implicit ones (hygiene, safety). The output has the same fields as
`knowledge/pinwheels_subgoals_v2.yaml` (id, wording, kind, step, met_when, good_enough, not_met_examples,
hard_to_see, why_essential, plus `steps_without_subgoal`), so the existing judging procedure applies unchanged.

The research question: can a fixed open model, from the recipe text alone, produce a list that (a) normal
recordings meet, (b) every bad dish breaks, (c) agrees with a human-reviewed list, and (d) catches real goal
failures while flagging fewer harmless deviations than NEON-style per-instruction requirements
(`docs/related_work.md`)?

## 2. Method: the generator

**Model: `Qwen/Qwen3-14B`** (open weights, Apache 2.0), text only, thinking off, greedy decoding.

- Why this one: it fits one A100 in bf16 (~30 GB, so also a 40 GB A100; our sbatch files ask for
  `gpu:a100:1` without a memory constraint); it is already in `cache/hf` and already used in this project (ladder
  v2/v3, WHAT judge), so its loading code (`llm_generate` in `scripts/ladder_v2.py`) is tested.
- Considered: `Qwen/Qwen3-32B` (better reasoning, but ~65 GB bf16 needs an 80 GB A100). Rule: the model is chosen
  on Pinwheels only and frozen before any test list is generated. Switch to 32B only if 14B fails the dev rule
  checks in step 6, and only if an 80 GB A100 can be requested.
- Known risk: the Qwen3-14B v2 ladder questions broke several design rules (`docs/status.md`, open item 1). The
  dev checks below are there to catch this before the test lists are made.

**Reproducibility.**
- Pin the HF revision (commit hash of the cached snapshot), transformers and torch versions; batch size 1;
  `do_sample=False`; `enable_thinking=False`; seed 0. All written to `config.json` with the prompt file's SHA-256
  and the git commit, as every run here does.
- Run the frozen setup twice on Pinwheels and diff the outputs. If they differ, record it in
  `docs/limitations.md` and keep the first run.
- Raw model text is saved (`raw.txt`); parsing into yaml is a deterministic script. No hand edits of the output,
  ever. An unparseable test output is reported as a failure, not fixed.

**Prompt, kept in the repo.**
- `prompts/subgoal_generator_v1.txt`: task-generic. It states the definitions and rules of
  `docs/subgoal_framework.md` (goal = explicit + implicit part; worded by function; no measurements; named tool only
  if only that tool works; `good_enough` line; partly met = not met; some steps have none; hygiene includes hands
  and mouths; judgeable from egocentric 360p video) and the output schema.
- **No Pinwheels content and no worked example.** A Pinwheels example would make the Pinwheels agreement score
  meaningless and might steer the test lists. A script check (grep for Pinwheels step words) fails the run if the
  prompt contains any.
- Inputs filled into the prompt: recipe name, a goal line from a fixed template ("Make <recipe name> and serve it,
  safe to eat."), the step descriptions word for word and the task-graph edges from
  `external/captaincook4d_annotations/task_graphs/<recipe>.json`. Nothing else. (The v2 Pinwheels list also saw
  `knowledge/pinwheels.yaml`; test recipes have no such file, so the generator doesn't get it for Pinwheels
  either, to keep dev and test inputs the same.)

**NEON-style baseline, same model and inputs.**
- `prompts/neon_requirements_v1.txt`: per instruction, list the requirements as (role, value) pairs, roles from
  the ones visible in the NEON paper (Action, Object, Instrument, Manner, Destination, Invariant). The paper's
  prompt and full PIE-V-derived schema are in its supplement, which we don't have: this is an approximation and
  will be labeled as such.
- Output: `knowledge/<recipe>_neon_requirements.yaml`, one entry per (step, role, value).

**Files to add.**
- `scripts/generate_subgoals.py` (`--recipe`, `--prompt`, `--kind subgoals|neon`, `--out`). Refuses to overwrite
  an existing output file, and refuses to read any path in the blocked list (section 5).
- `scripts/check_subgoal_list.py`: schema check; flags digits and units (inch, minute, °, cup, tbsp...) in
  `wording` / `good_enough`; flags step references that are not in the task graph; counts implicit subgoals.
- `slurm/generate_subgoals.sbatch`, sourcing `slurm/env.sh`.

## 3. Scoring a subgoal list

All judgments are made the way `labels/subgoal_judgments.csv` was made: met / not_met / uncertain with a reason,
clip-only and resolved-from-outcome kept apart, Claude proposes from contact sheets (`scripts/subgoal_sheets.py`),
Zilu reviews. Judgments are made by hand, not by a VLM, so the scores measure the list, not a detector's eyesight.

**(a) Necessity.** Every subgoal x every normal recording. Report: number of subgoals met in all normals; the
not_met cases (each is either a non-essential subgoal or a mistake in the normal recording, decided case by case
and written down); uncertain count after resolution.

**(b) Coverage.** Every recording with `dish_ok=no` (labels/recording_outcomes.csv) should have at least one
subgoal not_met that touches the bad part of the dish. Report covered / bad-dish recordings, and, for
`dish_ok=yes` recordings, how many have any not_met (implicit-goal failures, e.g. hygiene, are listed apart,
since they can fail with a fine dish).

**(c) Agreement with a human-reviewed list.** Pinwheels: `knowledge/pinwheels_subgoals_v2.yaml`. Test recipes: a
reference list is needed (open question 2). Matching is one-to-one by function: Claude proposes the matches, Zilu
checks. Report matched, generated-only (and whether each would be essential), reference-only (missed), implicit
subgoals matched, and rule breaks (measurements, named tools).

**(d) Comparison with NEON-style requirements.** Both lists are judged by the same judge on the same clips, with
items from the two lists shuffled together and their source hidden. Judged clips: every clip of a labeled mistake,
and the same step's clips in the normal recordings; items judged on a clip are the ones attached to its step, plus
end-of-video items on the final step.
- *Real goal failures* (ground truth that neither list defines): recordings with `dish_ok=no`, and mistakes with
  `safety_issue=yes`.
- *Harmless deviations*: labeled mistakes with derived `severity=harmless`; reported for sure-harmless and
  harmless-from-cant_tell separately.
- Per list: failures caught (at least one item not_met that touches the failure) / all failures; harmless
  deviations flagged (at least one item not_met) / all harmless deviations; false flags on normal clips; list size
  (a longer list catches and flags more, so size is reported next to both counts).
- Counts are small (Pinwheels: 6 bad dishes, 3 critical mistakes). Report counts with denominators per recipe;
  no significance claims.

Expected [ours, a hypothesis]: NEON-style requirements catch about as many explicit failures, flag many more
harmless deviations (tool and manner changes), and miss implicit (hygiene) failures.

## 4. Data split

- **Development: Pinwheels** (CaptainCook4D activity 10). Prompt and model may be changed while scoring on it.
- **Test: Microwave Egg Sandwich (activity 1) and Sauted Mushrooms (activity 20).**
  - Why: among the recipes with the most Timing / Temperature steps (table in `docs/captaincook4d_format.md`):
    18 + 5 steps (11 of 18 recordings) and 14 + 6 steps (7 of 14 recordings). One is microwave-based, the other
    stove-based, so both kinds of degree error appear. 5 and 6 normal recordings (from
    `data_splits/recordings_data_split_normal.json`): enough for the necessity check. 360p sizes 1.20 GB and
    2.05 GB. Alternatives with similar counts: Scrambled Eggs (2.50 GB), Dressed Up Meatballs, Zoodles (4 normals).
  - These recipes test what Pinwheels cannot: subgoals whose failure is a matter of degree (cooked through,
    not burned), the case NEON names as unsolved.
  - What was used to choose them: only the aggregate counts table in `docs/captaincook4d_format.md` (written
    2026-11-29), the list of normal recording ids, and the number of steps and edges in their task graphs (14 / 14
    and 20 / 23). No error description of either recipe was read. The same doc quotes a few unattributed Timing
    descriptions (e.g. microwave power, stove heat); Claude has read them, the generator never sees them.

## 5. Blind protocol for the test recipes

1. Freeze on Pinwheels: prompt files, model, revision, script. Commit and tag `subgoal-gen-frozen`.
2. Generate both test lists (subgoals and NEON-style) in one job, from the task-graph files only. Commit the two
   yaml files per recipe, their raw outputs and configs, and their SHA-256 in this doc. Tag `subgoal-test-lists`.
3. If a reference list for (c) is used, it is written and committed before step 4 too.
4. Only then: open the error files, download the videos (asking first, with sizes), extract clips, label.
5. Never revise the committed lists. A later improvement is a new file (`_v2`), and the frozen lists' scores are
   still the ones reported.

Blocked inputs until step 4 (the generator script refuses them; Claude doesn't open them for activities 1 and 20):
`annotation_json/error_annotations.json`, `annotation_csv/error_annotations.csv`,
`annotation_json/complete_step_annotations.json`, `annotation_json/step_annotations.json`,
`annotation_csv/step_annotations.csv`, and the parts of `docs/captaincook4d_format.md` beyond the counts table.

Labeling order after step 4: `dish_ok` per recording before anyone looks at the judged lists, then the mistake
labels as in CLAUDE.md, then the subgoal and requirement judgments.

## 6. Order of work and checkpoints

1. Write the two prompts and the scripts (laptop). **Zilu reviews the prompts.**
2. Dev run on Pinwheels (one short GPU job; minutes). Rule checks (`check_subgoal_list.py`) and (c) against v2.
   At most 3 prompt versions, each kept and logged; only the rule checks and (c) are used to choose among them.
3. Freeze. Determinism check (second run, diff).
4. Score the frozen Pinwheels list on (a), (b), (d) (new hand judgments on the 12 recordings).
5. Generate and commit the test lists (section 5). **Zilu checks the commit before anything else is opened.**
6. Ask before downloading test videos (1.20 + 2.05 GB at 360p); extract clips; labels; judgments; scores.
7. Report: `docs/subgoal_prediction_report.md`.

When the plan is adopted, add to `docs/limitations.md`: the generator is from the same family as the judge and
VLM; the NEON-style baseline is an approximation without the paper's supplement; test recipes were chosen using
aggregate error-type counts; dev prompt selection on one recipe; hand judgments are proposed by Claude, who has
read the Pinwheels errors.

## 7. Open questions for Zilu

1. Test recipes: Microwave Egg Sandwich and Sauted Mushrooms, or another pair from the table?
2. Reference list for (c) on the test recipes: written by you blind, by a blind Claude subagent and reviewed by
   you (as v2 was), or skip (c) on test recipes?
3. Judging for (d): by hand as planned (roughly 15–25 judged clips per recipe x the items of their steps), or a
   VLM with NEON's rank-against-normals as a second, automatic judge?
4. Goal line template: is "Make <recipe name> and serve it, safe to eat." the goal you want given, or should the
   goal come from the last step's text?

## Dev log (Pinwheels, 2026-12-06)

Three prompt versions, the most the plan allows; each run is committed under `results/subgoal_gen_dev_<jobid>/`.
All Qwen3-14B @ 40c06982, greedy, thinking off, on an A100-SXM4-80GB.

| Run | Prompt | Conditions | Rule problems | Seen by eye |
|---|---|---|---|---|
| 12443351 | v1 | 8 | 0 | Misses both filling layers, the fastening and slicing the whole roll; names tools (floss, paper towel); calls toothpicks left in the dish a failure although the recipe leaves them in; fails any reuse of an unwashed utensil. |
| 12447395 | v2 (step notes, components, essential test, hands/mouth) | 15 | 1 ("two") | Covers the components, but one condition per step; every step noted "needed"; names floss, toothpicks, paper towel. |
| 12448404 | v3 (function first: draft, checks, final) | 8 | 0 | Short and mostly functional; drops floss as a method. Still: one condition bundles assembly, rolling and cutting; no fastening condition; "clean the knife" names a tool; "no shared utensils" is too strict; "without overlapping" contradicts jelly over nut butter; drops the injury condition from its draft. |

**Frozen: prompt v3 with Qwen3-14B** (tag `subgoal-gen-frozen`). Reason: the plan's limit of three versions is
reached and the rule checks pass, so Qwen3-32B is not used. The remaining faults are kept as a finding about the
generator rather than tuned away on the dev recipe. The comparison with `knowledge/pinwheels_subgoals_v2.yaml` is
by eye only (scoring (c) is postponed).

Model loading from /projects took 53 min in the first two jobs and 3 min in the third (file-system cache);
the script now loads the model once per job.

Determinism check: the test job also reruns Pinwheels with prompt v3; its `raw_sha256` must equal run 12448404's
(`5ebe3adb7bf51fadbd9ca82ae02dbacec7f66ecb7d440bef70d20901b1dee9d7`).

## Blind test lists (job 12448561, 2026-12-06)

Generated with the frozen setup (tag `subgoal-gen-frozen`) from the task graphs only; committed unedited before any
error file of activities 1 or 20 was opened. Tag `subgoal-test-lists`.

- **Determinism:** the Pinwheels rerun in this job has raw_sha256 5ebe3adb…, identical to dev run 12448404.
- **Microwave Egg Sandwich:** 6 conditions, rule problems 0. `knowledge/microwaveeggsandwich_conditions.yaml`
  (byte copy of `results/subgoal_gen_test_12448561/microwaveeggsandwich__subgoal_generator_v3_conditions.yaml`).
- **Sauted Mushrooms: PARSE FAILURE.** The model's YAML has unquoted values containing ": " (e.g. the ingredient
  list in its first condition), so `yaml.safe_load` rejects it. The raw text is complete (12 conditions) and kept in
  `results/subgoal_gen_test_12448561/sautedmushrooms__subgoal_generator_v3_raw.txt`. Per the protocol it is reported as a failure; no list file
  exists. Whether a parse-only fix may be applied is Zilu's decision.
  - **Format failure recovered by quoting (approved by Zilu, 2026-12-06).** `scripts/quote_yaml_values.py` wraps in
    double quotes every value that contains ": " and is not already quoted, and checks that removing the quotes
    gives back the raw lines. It changed 3 lines (the ingredient-list sentence, once each in draft, checks and
    conditions) and no words. The raw output is untouched (SHA-256 unchanged, ca712fd4…); the quoted text is
    `sautedmushrooms__subgoal_generator_v3_raw_quoted.txt`, the parsed list (12 conditions, rule problems 0)
    `sautedmushrooms__subgoal_generator_v3_conditions.yaml`, marked `status: generated_recovered_by_quoting`, with a
    byte copy at `knowledge/sautedmushrooms_conditions.yaml`. The generator itself is unchanged: this counts as one
    format failure out of three test-job outputs, and it is reported as such.

SHA-256 of the committed files:
```
625d52cdc9dc8556ed7a9d0e63e7f0476b09c1735dc63673c0c3efec189f45de  microwaveeggsandwich__subgoal_generator_v3_raw.txt
5ebe3adb7bf51fadbd9ca82ae02dbacec7f66ecb7d440bef70d20901b1dee9d7  pinwheels__subgoal_generator_v3_raw.txt
ca712fd4dd3448d5f3827cd348067f7dff8b17fc25c0614605ddf9917578c13a  sautedmushrooms__subgoal_generator_v3_raw.txt
eef6be9faa728d2772bab0d45043f7819e6c62a9c3be861617c4c91cdac39db8  microwaveeggsandwich__subgoal_generator_v3_conditions.yaml
7ccc12e244a6612f6dbef036cc45ddea9b18db01451cc61c45e0e66034daffed  pinwheels__subgoal_generator_v3_conditions.yaml
```
Added after the quoting recovery:
```
dd6abdd2a4d2036058b27b7782d84788f6ad9093a77f0e12aaa291dabbc597a3  sautedmushrooms__subgoal_generator_v3_raw_quoted.txt
d55d93823e1ab4f8e7ca5558691059f08f7a5b3c618af97ecaa5363a17509311  sautedmushrooms__subgoal_generator_v3_conditions.yaml
```

## Review of the test lists (Zilu)

`labels/subgoal_review_microwaveeggsandwich.csv` and `labels/subgoal_review_sautedmushrooms.csv`, made by
`scripts/make_subgoal_review.py` from the generated lists. One row per condition (`row_type=condition`, its text
copied for reading) with `verdict` = keep / not_essential / reword / wrong_when and a free `note` (for reword, the
suggested wording; for wrong_when, the right step or end). Below them, empty `row_type=missing` rows for conditions
the list lacks: fill `condition`, `when`, `good_enough` and `note`, leave `verdict` empty. The generated files are
never edited; the review lives only in these CSVs.

**Review skipped (Zilu, 2026-12-07).** Zilu decided not to review the two test lists, because these recipes are
unfamiliar. The review sheets stay empty, and step (3) of the approved scope is waived. The
lists are scored as generated. From here on, the error files of activities 1 and 20 may be opened, under the rules of
`docs/small_test.md` (half-1 errors only, half 2 kept closed until its judgments are done).
