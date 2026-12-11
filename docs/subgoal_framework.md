# Subgoal framework

A way to define what counts as a mistake from what the task is for, instead of from the dataset's error tags.
Started 2026-12-01. Pinwheels (CaptainCook4D activity 10) is the first task it is applied to.

## Definitions

- **Goal.** Every task goal has two parts:
  - an **explicit** part: the end product the recipe names (for Pinwheels: pinwheels on a plate);
  - an **implicit** part: the product is safe to eat (no contamination, nothing inedible left in it, no injury).
- **Essential subgoal.** A condition that *every* successful execution of the task meets.
  - Worded by **what it does**, not how it looks: "the roll holds together through slicing", not
    "the roll is 1.5 inches thick". A number from the recipe becomes a subgoal only if missing it makes the
    product fail.
  - Worded so it is **clearly met or not met**. **Partly met counts as not met.**
  - Each subgoal belongs to a step (it must hold when that step ends) or to the **end of the video** (it must
    hold for the finished product).
  - **Hygiene** (and safety in general) is an implicit subgoal: it comes from "safe to eat", not from a recipe line.
  - **Some steps may have no subgoal.** A step can be a means that any of several other actions could replace.
- **Mistake.** An essential subgoal that is not met.
- **Not a mistake.** A different way of doing a step that still meets every subgoal (another tool, another order
  of sub-actions, a different amount that still works). Under this framework such a deviation is a *variation*,
  even if the dataset tags it as an error.

## General rules for writing subgoals (added 2026-12-01, round 2)

- **Fixed per task.** One list per task, written before looking at any recording or label, and used unchanged for
  every recording. A recording never gets its own subgoals.
- **Worded by function, with no recipe measurements.** No inches, counts, times or temperatures in a subgoal.
  "The roll holds together through slicing", not "5 toothpicks 1 inch apart".
- **Each subgoal has a common-sense "good enough" line** (`good_enough` in the yaml): how much deviation still
  counts as met. E.g. a small leak is fine if enough filling stays in the roll. Partly met still counts as not met,
  but "partly" is measured against this line, not against a perfect result.
- **Variation seen in good recordings doesn't fail a subgoal.** If a normal recording (or one with a good dish)
  shows something, that thing is within good enough. Where the wording and the normal recordings disagree, the
  wording is wrong.
- **Hygiene includes hands.** Bare hands touching food after touching something dirty, or used in place of a tool
  to clean a utensil that goes back into food, fail the hygiene subgoal, as do dirty surfaces and mouths.

## Judging recordings

Each subgoal in each recording gets one of:

- `met`: clearly within good enough.
- `not_met`: clearly outside good enough.
- `uncertain`: can't be decided, with `uncertain_reason`:
  - `borderline`: visible, but close to the good-enough line;
  - `resolution`: the relevant thing is too small or hidden at 360p (thin toothpicks, floss, a small leak).

Two judgments are kept apart:

1. **Clip-only judgment:** from the frames of the subgoal's own step (or, for end_of_video subgoals, the final
   step).
2. **Resolved judgment:** an `uncertain` clip-only judgment may be resolved from later in the same recording
   (e.g. a roll that stays closed through slicing shows the roll was closed enough). It then gets the resolved
   value and `resolved_by=outcome`. Judgments that were not uncertain, or could not be resolved, get
   `resolved_by=none`.
   For a `when: end` subgoal (no later frames), an `uncertain` clip judgment may instead be resolved from earlier
   frames of the same recording that clearly show the state, if nothing seen afterwards changes it:
   `resolved_by=earlier_frames` (allowed by Zilu, 2026-12-11, first used in the small test).

The count of cases that stay `uncertain` after resolution is reported. It estimates how often an assistant would
have to ask the user.

**Offline vs online (future work).** Offline (whole recording available), uncertain cases are resolved from the
outcome later in the recording, as above. Online (while the person works) there are two choices for an uncertain
case: **ask the user now**, which interrupts but leaves time to fix the problem, or **wait and see**, which doesn't
interrupt but may warn too late to fix anything. Choosing between them is future work.

## How it relates to the existing labels

- The dataset's error tags (`dataset_error_type` in `labels/mistake_tags.csv`) are deviations from the recipe
  text. The subgoal framework asks a narrower question: did the deviation break something the task needs?
  So every subgoal failure should show up as a dataset error (or a missing step), but not every dataset error
  has to break a subgoal.
- `what_happened` / `what_should_happen` (Q1 / Q2) still describe how visible a deviation is and whether the rule
  is needed. They are kept. A subgoal break is a third, separate question.
- Severity (`result_affected`, `later_trouble`, `safety_issue`) is close but not the same: severity is what the
  recording shows happened; a subgoal is a condition that either holds or not at a point in time. An explicit
  end-of-video subgoal failing should line up with `dish_ok=no` in `labels/recording_outcomes.csv`; an implicit
  (hygiene) subgoal can fail with a dish that looks fine.

## Procedure (Pinwheels)

1. **Blind subgoal list.** A subagent that sees only the step descriptions, the task graph
   (`external/captaincook4d_annotations/task_graphs/pinwheels.json`) and `knowledge/pinwheels.yaml` writes
   `knowledge/pinwheels_subgoals.yaml`: id, wording, explicit or implicit, step (or end of video), and the
   visible state that shows it is met. It sees no labels, error descriptions, results or review sheets. The file
   is committed before anything reads the error files, so the list cannot be fitted to the known mistakes.
2. **Necessity check.** In the 4 normal recordings, every subgoal should be met (that is what "essential" means).
   A subgoal a normal recording fails is either not essential (reword or drop) or the normal recording has a
   mistake of its own.
3. **Coverage check.** In each recording with `dish_ok=no`, at least one subgoal should fail in a way that
   explains the bad dish. If none does, the list is missing a subgoal.
4. **Mistake mapping.** For each of the 67 labeled mistakes, which subgoal it breaks, or `none`:
   `labels/subgoal_breaks.csv`, status `proposed` until reviewed.

## Files

- `knowledge/pinwheels_subgoals.yaml`: **v1**, the first blind list (13 subgoals, commit 9583b9d). Frozen: never
  edited; results in `docs/subgoal_report.md` and `labels/subgoal_breaks.csv` use it.
- `knowledge/pinwheels_subgoals_v2.yaml`: **v2**, a second blind list written with the round-2 rules (a
  `good_enough` line per subgoal), by a fresh agent that saw only the step texts, the task graph and
  `knowledge/pinwheels.yaml`. Reviewed by Zilu 2026-12-01 (no changes).
- `labels/subgoal_judgments.csv`: v2 judgments, one row per recording x subgoal (144): recording_id, subgoal_id,
  clip_judgment, clip_uncertain_reason, resolved_judgment, resolved_uncertain_reason, resolved_by, evidence, status.
- `labels/subgoal_breaks.csv`: one row per mistake in `labels/mistake_tags.csv`; `v1_*` columns (list v1) and
  `v2_*` columns (list v2).
- `docs/subgoal_report.md`: v1 results. `docs/subgoal_report_v2.md`: v2 results (necessity, dish_ok, v1 vs v2,
  uncertain rate).
