# Assumptions and limitations

A running list. Each entry says what is assumed or limited, why, and where it is documented. Add to it whenever a
new choice narrows what the results can claim (rule in CLAUDE.md, "Working rules for Claude"). Last updated
2026-12-01.

## Setting

- **Isolated step clips only.** We assume clips are perfectly cut, nothing outside the clip changes whether it
  is a mistake, and step boundaries are given. Why: the study varies only the prompt's knowledge, so each clip
  must be judged on its own. Real-time and whole-video settings come later. Where: CLAUDE.md, "Mistake labels",
  "Clip setting".
- **Context from earlier frames is labeled but not shown to the model.** `seen_with_context`, context=earlier_frame
  marks mistakes that need information from outside the clip. Why: the human test person may remember earlier
  frames, but the model sees only the clip. Where: CLAUDE.md, "Mistake labels" (test person).
- **A deviation counts as a mistake even if fixed later** (`fixed_in_clip`, `fixed_later` in note). Why: the
  label describes what happened in the clip, not the outcome. Where: CLAUDE.md, "Clip setting".
- **Order errors and missing steps are left out of the single-clip metrics.** Why: they depend on what came
  before, and an omitted step usually has no clip. They need per-video questions. Where: CLAUDE.md,
  "Experiment design" and "Mistake labels", "Rules".
- **360p input.** Videos are the GoPro 360p files; the VLM gets at most 640x360 pixels at 2 fps. Why: storage
  and GPU cost. Small objects (knife tips, floss, toothpicks, leaks) may be invisible; Q1 is judged at this
  resolution and marked unsure_label=1, note "resolution", where higher resolution might show it. Where: CLAUDE.md,
  "Mistake labels", "Rules"; `scripts/run_vlm.py` (`--max-pixels`, `--fps`); docs/captaincook4d_format.md,
  "GoPro 360p videos".

## Data

- **One recipe.** All results so far are CaptainCook4D Pinwheels: 12 recordings, 198 clips (67 mistaken,
  131 correct). Why: pilot scope. Effects may not carry over to other recipes or datasets (EgoPER is pending).
  Where: CLAUDE.md, "Data"; docs/captaincook4d_format.md.
- **Small sample, wide intervals.** Intervals are a recording-level bootstrap over 12 recordings; some label
  groups are tiny, for example 5 critical mistakes. Why: one recipe. Where: `scripts/evaluate.py`.
- **Mistakes are partly planned, partly natural, and we can't tell which.** The paper used error scripts and
  impromptu errors, some unintentional, but the files don't say which strategy each recording used. Why it
  matters: planned errors may look staged, and a later error may be planned on its own rather than caused by an
  earlier one. Where: docs/captaincook4d_format.md, "Were the mistakes planned?".
- **Several mistakes per recording.** Mistaken recordings have many errors, so a consequence (an irregular dish,
  a slow step) usually can't be pinned on one of them. Why: that is how the dataset was recorded. Effect:
  result_affected is cant_tell when another mistake could explain the outcome (check 3). Where: CLAUDE.md,
  "Severity".

## Labels

- **Labels have one reviewer, and only the core columns are reviewed so far.** Claude proposed every column.
  Zilu reviewed what_happened, what_should_happen and required_rule for all 67 rows (status=core_checked) and
  changed none of them; the severity columns, potential_severity and interacts_with are still proposals. Why: no
  second annotator yet. Where: labels/mistake_tags.csv (status); CLAUDE.md, column list.
- **Severity is judged only from what the recording shows, and much of it is cant_tell.** 33 of the 64 harmless
  rows could change if a cant_tell were resolved the other way; a severity counts as sure only if no resolution
  of its cant_tell values could change it. Why: the outcome is often not visible at 360p, or
  several mistakes could explain it. Results are reported both ways (`sev=... sure` / `sev=... from cant_tell`).
  Where: CLAUDE.md, "Severity"; `scripts/derive_severity.py`; `scripts/evaluate.py`.
- **result_affected=yes is strict, so it is rare (1 of 67).** yes needs the dish to differ in the part this
  mistake touched, with no other mistake that could explain it (check 3) and no such difference in the normal
  dishes (check 4); otherwise cant_tell. A dish that differs only elsewhere, or a mistake that never touches the
  dish, is no. Why: avoid crediting a dish change to the wrong mistake. Normal variation comes from only 4 normal
  recordings, and "the part this mistake touched" is a judgment call. Where: CLAUDE.md, "Severity"; the note
  column of labels/mistake_tags.csv.
- **potential_severity is an expectation, not an observation, and was proposed after seeing the dishes.** It says
  how bad a mistake would be alone, from the recipe and the error text, with recordings that have few other
  mistakes as evidence (knife slicing in 10_31). Why: mistakes compound, and the observed severity can't separate
  them. Hindsight may push it toward explaining the dishes I had already seen; scissors (4 rows) are cant_tell for
  lack of clean evidence. Where: CLAUDE.md, "Severity"; labels/mistake_tags.csv (`potential_severity`, note).
- **interacts_with and dish_ok are coarse.** interacts_with marks overlap by object or part of the dish, judged by
  hand, without a size of the effect. dish_ok compares one end frame per recording with only 4 normal dishes.
  Missing steps have no row in mistake_tags.csv, but they can explain a bad dish (10_42 skipped the toothpicks), so
  they are listed in labels/recording_outcomes.csv. Where: CLAUDE.md, "Severity"; labels/recording_outcomes.csv.
- **A later labeled mistake doesn't count as later_trouble for an earlier one** (rows 27, 30). Why: it may have
  been planned on its own, and the paper never says one error was a reaction to another. Where: CLAUDE.md,
  "Severity"; docs/captaincook4d_format.md, "Were the mistakes planned?"; the note column of those rows.
- **Step duration is not evidence of later_trouble.** A slow step can't be pinned on one mistake, and 4 normal
  recordings are not a fair baseline. Durations are still printed on the review sheets as hints of where to
  look. Where: CLAUDE.md, "Severity"; `scripts/later_step_durations.py`.
- **later_trouble was checked coarsely.** I checked frames, not full video: two frames per step, and eight per
  slow step. Why: cost. A redo or extra action between frames could be missed (row 58 is cant_tell for this
  reason). Where: the note column of labels/mistake_tags.csv.
- **Knowledge text is hand-written or LLM-drafted, then checked.** Why: CaptainCook4D gives step text, not key
  states or details. Wording choices may help or hurt. Where: knowledge/pinwheels.yaml; CLAUDE.md, "Experiment
  design".
- **Subgoal checks are one annotator's reading of 360p frames.** The necessity and coverage checks and
  `labels/subgoal_breaks.csv` (all `proposed`) were judged by Claude from 6 sampled frames per clip. Thin objects
  (toothpicks, floss, small leaks, thin jelly) can't be read, so 11 of 67 rows are cant_tell and several normal-
  recording checks are unconfirmed. The end-of-video subgoals were judged from the same dish evidence as dish_ok,
  so their agreement with dish_ok is partly circular. The subgoal list was written blind, but the mapping was not.
  Where: `docs/subgoal_report.md`, `docs/subgoal_framework.md`.

- **Subgoal "good enough" lines are common-sense judgments.** From v2 on, each subgoal carries a hand-written
  (agent-drafted, Zilu-reviewed) line for how much deviation still counts as met, and anything seen in a good
  recording is taken to be within it. So whether a deviation is a mistake depends on where that line is drawn, and
  the 4 normal recordings are a small sample of acceptable variation. Uncertain cases resolved from later in the
  recording (resolved_by=outcome) use information an online assistant would not have yet; they are kept apart from
  clip-only judgments. Where: `docs/subgoal_framework.md`; `knowledge/pinwheels_subgoals_v2.yaml`.

- **v2 subgoal judgments come from 5 judges reading sampled frames.** Claude judged the normal recordings and 4
  subagents with one written brief judged 2 mistaken recordings each; one reading difference (sg_pinwheels_on_plate)
  was harmonized by hand, others may remain (e.g. sg_jelly_layer when the order is reversed). Hygiene subgoals count
  as met when no event shows in 6 frames per clip, so short touches are missed and the hygiene uncertain rate is a
  lower bound. Steps with only an Order Error have no extracted clip, so their state was judged from the next clip.
  Where: `docs/subgoal_report_v2.md`; `labels/subgoal_judgments.csv`.

## Models and scoring

- **One model.** All detection results use Qwen3-VL-8B-Instruct, greedy decoding, one seed. Why: pilot scope.
  Where: `scripts/run_vlm.py`; each run's config file.
- **The judge is from the same model family.** The judge of the WHAT line is Qwen3-14B, text-only, thinking off.
  The VLM is Qwen3-VL-8B. Why: open weights and runs on our GPUs. Shared biases are possible, so the judge is not
  fully independent. 20 verdicts are waiting for a hand check. Where: `scripts/judge_what.py` (docstring);
  labels/judge_check_w1.csv.
- **Expected answers for correct clips come from the recipe.** For a correct clip, a perception question's right
  answer is `recipe_answer`, which assumes the person followed the recipe. Why: correct clips have no error
  description to draw from. This may be wrong for parts of a step the annotators didn't check. Where:
  labels/perception_questions.csv (`recipe_answer`); `scripts/run_perception.py`.
- **Correct clips get more perception questions than mistaken clips.** A mistaken clip gets its own question; a
  correct clip gets every question of its step. In ladder version 3, one wrong perception answer can cause a false
  alarm, so correct clips are more exposed. 18 correct clips in steps without a question are left out of version
  3. Where: `scripts/run_perception.py`; `scripts/ladder_v3.py`.
- **F1 is never reported alone.** Answering YES to everything still scores a high F1. Pair accuracy and the
  text-only baseline are reported next to it. Where: CLAUDE.md, "Metrics".
- **Subgoal generator: one fixed open model, prompt chosen on one recipe.** Essential-condition lists are generated
  by Qwen3-14B (greedy, thinking off), the same family as the WHAT judge and the VLM. Prompt v3 was chosen among
  three versions on Pinwheels by Claude, who knows the Pinwheels errors; the prompt is task-generic but the choice
  may still fit Pinwheels. The frozen prompt still bundles conditions, names some tools and misses some (dev log in
  the plan). Where: `docs/subgoal_prediction_plan.md`; `prompts/subgoal_generator_v3.txt`.
- **Subgoal test recipes were chosen from error-type counts.** Microwave Egg Sandwich and Sauted Mushrooms were
  picked because they have many Timing / Temperature steps (aggregate counts only, no descriptions). This selects
  for degree errors on purpose; results on them are not typical of CaptainCook4D. Where:
  `docs/subgoal_prediction_plan.md`, section 4.
- **Small test (A vs B) is tiny and within-recipe.** Two folds over 32 recordings of two recipes: 11 normals for
  necessity, 5 failed dishes for coverage (20_39 and 20_47 `cant_tell`, left out). Split once by person (no cook in
  both halves; seed 0 breaks ties), not stratified on dish outcome. Each B list sees the other half's mistakes of the
  same recipe, kitchens and annotators, so it measures within-recipe transfer only. Judgments are proposed by fresh
  LLM subagents (one per fold) that see neither method, error text nor dish labels; Zilu checks them. Where:
  `docs/small_test.md`; `labels/small_test_split.csv`.
- **The blind test lists were never reviewed by a person.** Zilu skipped the planned review of the A lists (the recipes are
  unfamiliar). So no human checked that their conditions are sensible before scoring, and scoring (c)
  has no reference list. Where: `docs/subgoal_prediction_plan.md` (end), `docs/small_test.md`.
- **Method B's prompt was frozen after a single dev run, with a known flaw.** On Pinwheels, B v1 required a specific
  tool (floss) that a cook with a fine dish did not use, against the prompt's own guidance. B lists may over-require
  tools or methods, which would lower B's necessity. Where: `docs/small_test.md` ("B prompt: develop on Pinwheels").
- **Small test results are dominated by uncertain judgments and are unchecked.** Many conditions (cheese melted,
  oil hot, garlic cooked, seasoning) can't be seen in 6 sampled frames per step at 360p, so necessity spans 19-1
  (A) and 19-4 (B) of 25 fine dishes. `resolved_by=earlier_frames` was applied to all eligible fold-2 rows by a
  dedicated judge, but fold 1's eligible rows only as its own judge chose (10 of 56), so the two folds still differ
  in how hard the rule was pushed. Explained coverage rests on one text-only judge's `explains` calls (85 rows).
  Everything is `proposed` until Zilu checks it. Where: `docs/small_test.md` ("Results", "Rescore").
- **Benchmark design (draft): recipes chosen for Timing/Temperature errors, judged by LLM subagents.** The three new
  test recipes are the ones with the most Timing + Temperature error steps, so the benchmark over-represents errors
  of degree; two of the five test recipes were already studied in the small test. Conditions and dish labels are
  judged by fresh LLM subagents, checked by Zilu on a subset. Where: `docs/benchmark.md` (sections 2, 3, 6).
