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

- `knowledge/pinwheels_subgoals.yaml`: the blind list (step 1).
- `labels/subgoal_breaks.csv`: one row per mistake in `labels/mistake_tags.csv` (step 4).
- `docs/subgoal_report.md`: results of steps 2 to 4.
