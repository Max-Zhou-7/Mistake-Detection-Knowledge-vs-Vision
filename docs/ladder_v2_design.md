# Ladder version 2: state-check questions from the knowledge text (design, not run)

Status: built 2026-12-01 (scripts/ladder_v2.py, slurm/ladder_v2.sbatch); draft questions generated (knowledge/pinwheels_state_questions.yaml, status proposed), not run yet. See docs/status.md.

## Where it sits on the ladder
1. **Version 1, direct question**: video + knowledge text -> "Did the person make a mistake?" (run_vlm.py).
2. **Version 2, state checks (this doc)**: questions are made from the knowledge text only, the video model
   answers them, and a text-only LLM compares the answers with the rules.
3. **Version 3, upper bound** (ladder_v3.py): same comparison step, but the questions were written knowing each
   clip's error (labels/perception_questions.csv), with the model's or the true answers.

Version 2 is what a deployable system could do: nothing in it depends on the error annotation.

## Steps
1. **Make questions per step (once per task, no video).**
   - Input: the level-4 and level-5 lines for that step, plus the step name. Never the error descriptions.
     Level-4 lines already name their step ids in the yaml comments. Level-5 lines need the same mapping;
     add it by hand in `knowledge/{task}.yaml` (7 lines for Pinwheels).
   - Generator: Qwen3-14B, greedy decoding, then checked by hand (status proposed -> checked, as for the labels).
   - Rules for each question:
     - Ask what is there or what happens, and never state the expected value. Ask "What does the person spread
       with?", not "Is a butter knife used?", so the question doesn't hint at the rule.
     - Open short answers, not multiple choice, for the same reason.
     - One question per checkable state in the line.
     - Level-5 questions ask for the number ("how many", "about how far").
   - Plus one fixed question for every step: "Does anything spill, drop, leak or break in this clip?". The rules
     never mention mishaps, so without it the `obvious` mistakes have no question.
   - Output: `knowledge/{task}_state_questions.yaml`, keyed by step id and level (4 or 5).
2. **Video model answers (Qwen3-VL-8B, the same settings as wording 1).**
   - Every clip of a step gets all of that step's questions, mistaken and correct clips alike. This fixes the
     asymmetry in version 3, where a mistaken clip has only its own question.
   - Short generated answers (max 24 tokens). Run with video and text-only.
3. **Comparison (Qwen3-14B, the same prompt as ladder_v3.py).**
   - Rules at level k, plus the step name, plus the Q&A for the questions up to level k: level 4 gets the
     level-4 questions; level 5 gets the level-4 and level-5 questions.
   - Output: MISTAKE/WHAT, with P(YES) from the logits.
   - Level 3 has no state lines, so version 2 starts at level 4, unless we add one open question at level 3
     ("Describe what the person does in this clip").
4. **Score as for versions 1 and 3**: evaluate.py (rates, pair accuracy, AUC), the judge for right-reason catches,
   and a coverage check: for each of the 67 mistakes, does any generated question touch the error?
   Coverage = what the knowledge text can catch at all.

## Draft questions for 3 steps
I wrote these by hand from the level-4 and level-5 lines below, to show the target style; the generator would make
the real set. They use no error descriptions. Source lines are quoted from `knowledge/pinwheels.yaml`.

**Step 112: Spread nut butter onto the tortilla, leaving the edges uncovered.**
- Level 4, from "Nut butter is scooped with a butter knife and spread onto the tortilla, with the edges left uncovered":
  1. What does the person use to spread?
  2. What is being spread onto the tortilla?
  3. How far does the spread reach toward the edge of the tortilla?
- Level 5, from "Leave 1/2 inch uncovered at the edges when spreading the nut butter":
  4. About how wide, in inches, is any uncovered strip at the edge of the tortilla?
- Every step: Does anything spill, drop, leak or break in this clip?

**Step 110: Secure the rolled tortilla by inserting toothpicks.**
- Level 4, from "Toothpicks are inserted into the rolled tortilla, spaced apart":
  1. What does the person insert into the rolled tortilla?
  2. How are the inserted items spread along the roll?
- Level 5, from "Use 5 toothpicks, about 1 inch apart":
  3. How many toothpicks are in the roll?
  4. About how far apart, in inches, are neighbouring toothpicks?
- Every step: Does anything spill, drop, leak or break in this clip?

**Step 102: Continue slicing with floss to create more pinwheels.**
- Level 4, from "Slicing is done with floss: the floss slides under the roll, across the roll, and is placed
  between toothpicks; its two ends are crossed over the top and pulled in opposite directions":
  1. What does the person use to cut the roll?
  2. Does the cut go across the roll or along its length?
  3. Where is the cut made relative to the toothpicks?
  4. How does the person move the cutting tool to make the cut?
- Level 5, from "The floss goes perpendicular to the length of the roll, halfway between toothpicks" and "After
  the first floss cut, continue slicing with floss 3 more times, one pinwheel each time":
  5. Is the cut closer to one toothpick, or about halfway between two?
  6. How many slices are cut off in this clip?
- Every step: Does anything spill, drop, leak or break in this clip?

Question 2 of step 102 names both options, "across" and "along". That is mild, but the generator rule says
"never state the expected value", and naming both options keeps it from pointing at one. Check it when
reviewing the questions.

## GPU-time estimate (Pinwheels, 198 clips)
These are based on measured rates: Qwen3-VL-8B took about 1.2 s per video prompt plus decoding in the w1 grid;
Qwen3-14B took about 1.5 s per comparison in version 3 (to be confirmed by job 12250898).

| Part | Prompts | Estimate |
|---|---|---|
| Generate questions (17 steps, Qwen3-14B) | 34 | ~2 min |
| Video model answers: about 4-5 questions per step x 198 clips, video + text-only | ~1,800 | ~35 min |
| Comparison at levels 4 and 5, video and text-only answers | 792 | ~20 min |
| Judge | ~300 | ~5 min |
| **Total** | | **~1 GPU-hour** (two or three short jobs) |
