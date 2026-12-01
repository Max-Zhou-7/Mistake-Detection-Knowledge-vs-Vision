# CLAUDE.md

## Project
Study how much, and what kind of, prior knowledge a video-language model (VLM) needs to detect procedural mistakes. Keep the model and videos fixed, vary only the text knowledge in the prompt, and split results by mistake label (what_happened x what_should_happen).

## How to run things
- Repo: git@github.com:Max-Zhou-7/Mistake-Detection-Knowledge-vs-Vision.git (branch `main`).
- Code is edited here on the laptop, pushed to GitHub, then pulled on Explorer.
- **On the laptop, only read and write inside the project folder.** Don't search the home folder or look in
  Downloads, Desktop or Documents (outside this project). If a file from elsewhere is needed, ask Zilu for its path.
- Run cluster commands through SSH: `ssh explorer "cd /projects/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision && <cmd>"`
- PROJECT_ROOT=/projects/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision (the cluster checkout).
- Layout under $PROJECT_ROOT (git-ignored unless noted):
  - `data/`: datasets (e.g. `data/captaincook4d/`, `data/egoper/`)
  - `envs/mdkv`: the conda env
  - `cache/`: all caches (`cache/hf` = HF_HOME, `cache/pip`, `cache/conda_pkgs`, `cache/torch`, `cache/xdg`)
  - `logs/<jobname>_<jobid>.log`: Slurm logs
  - `figs/`: figures and frames for checking by eye
- Every sbatch script sources `slurm/env.sh`, which sets these paths and activates the env. By hand: `source ~/.bashrc; conda activate $PROJECT_ROOT/envs/mdkv`.

## Cluster rules (Northeastern Explorer)
- **Only read and write inside $PROJECT_ROOT.** No project files, data, envs or caches anywhere else on Explorer (not /home, /scratch, or other /projects/MCADS folders).
- Never run heavy work on login nodes: no installs, downloads, extraction or model runs. Use `sbatch`, or one-shot `srun -p short ... <command>`.
- Never paste commands after `srun --pty bash`; use batch jobs or one-shot srun.
- Transfers between the laptop and the cluster (scp, rsync) go through the transfer node, ssh host `xfer`, where
  /projects/... on Explorer is /work/... (PROJECT_ROOT is /work/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision
  there). Never transfer large data through the login node (`explorer`); use it only for commands.
- Check `squeue -u zhou.zilu` before resubmitting a job.
- GPU partition `gpu`, 8 h limit. Use A100 (H200 is often unavailable; avoid V100/T4).
- torch must be the CUDA 12.6 build (`+cu126`).
- HF_HOME=$PROJECT_ROOT/cache/hf; pip and conda caches also go in `cache/` (/home is full and must not be written to).
- /projects/MCADS is shared lab storage: check free space with `df -h /projects/MCADS` before large downloads. Do not modify the `aria` env.

## Data: CaptainCook4D (main dataset)
- Annotations: https://github.com/CaptainCook4D/annotations (cloned into `external/`, which is git-ignored). Field notes: `docs/captaincook4d_format.md`.
- Egocentric cooking recordings of many recipes, with normal and mistaken recordings and step-level error labels.
- Check `docs/captaincook4d_format.md` for what is confirmed before writing parsing code. Ask before downloading videos.

## Data: EgoPER (second dataset, pending access)
- Official repo: https://github.com/robert80203/EgoPER_official (no public download links; access by email request, see First tasks). Field notes: `docs/egoper_format.md`.
- 5 cooking tasks: coffee, tea, oatmeal, pinwheels, quesadilla. Recorded with HoloLens2.
- Files: `annotation.json` (timestamps, step names, step descriptions, action types incl. error type), `{task}_videos.zip`, `training.txt` / `validation.txt` / `test.txt`, `trim_start_end.txt`, `active_object.json`, `{task}_other_modalities.zip` (depth, audio, gaze, hands; not needed at first).
- Expected layout: `$PROJECT_ROOT/data/egoper/{task}/trim_videos/` and `frames_10fps/`.
- Error types in EgoPER: omission, addition, modification, slip, correction.
- Start with ONE task (tea or coffee) before downloading everything.

## Experiment design
Question per step clip (YES = mistake, matching the metrics): "Did the person make a mistake in this clip?" The model answers in two lines:
```
MISTAKE: YES or NO
WHAT: <if YES, the mistake in one sentence; if NO, none>
```
WHAT lets us check whether a YES names the real mistake, not just the right label. The exact prompt lives in `scripts/run_vlm.py`; every run saves the full prompt with each answer.

Step-named switch (separate from the knowledge level): from level 3 on, each clip runs both with and without a line telling the model which step the clip shows (`run_vlm.py --step-named both`). Levels 3 and 4 use a short step name without numbers (`step_names` in `knowledge/{task}.yaml`); level 5 uses the full recipe step text. Reason: in the first smoke test, without the step named, the model judged clips against the whole recipe and called every clip a mistake from level 3 on.

Order errors and omissions (Missing Step) cannot be judged from a single step clip: whether a step is out of order depends on what came before, and an omitted step usually has no clip at all (start/end = -1). They need per-video questions (the whole recording, or the stretch around where the step should be), not single clips. Keep them out of the single-clip metrics and report them separately.

Knowledge levels (prompt context):
1. Video only
2. + task goal
3. + step list
4. + key states per step
5. + precise details (times, amounts, temperatures)

Knowledge text per task lives in `knowledge/{task}.yaml`, one field per level. Written by hand or LLM-drafted then checked by me. Do not invent details not supported by the recipe.

Control: use paired correct vs mistaken clips of the same step, to check the model uses the video and not just the text.

## Mistake labels: two questions per mistake
Test person: perfect eyesight, has never seen this task, and watches this clip
(plus earlier frames of the same recording).
Context from earlier frames is labeled seen_with_context, context=earlier_frame. The model doesn't see these
frames in the clip setting, so this label marks mistakes that need information from outside the clip.

Q1. what_happened: can you tell what the person actually did?
- `seen`: directly visible in the clip. E.g. slicing with a knife instead of floss; spilled milk.
- `seen_with_context`: visible only with object or scene knowledge: reading a label,
  recognizing a container, or remembering an earlier frame. E.g. white powder that is salt,
  known only because it came from the salt shaker. Record the kind in `context`
  (label / container / earlier_frame / other).
- `not_seen`: cannot be told from the frames at all; needs a measurement or another sense
  (time, amount, temperature, taste, a hidden state). E.g. tea steeped 1 minute instead of 3.

Q2. what_should_happen: do you need the task's rule to know it is wrong?
- `obvious`: wrong in any task (spilling, dropping, breaking).
- `needs_rule`: wrong only given this recipe (wrong tool, ingredient, count, order of a sub-step).

Clip setting (labeling rules for now):
- We use isolated step clips only. Assumptions: clips are perfectly cut, nothing outside the clip changes
  whether it is a mistake, and step boundaries are given.
- A deviation that happens in the clip counts as a mistake, even if it is fixed later in the clip
  (note `fixed_in_clip`) or after the clip (note `fixed_later`, if known).
- Severity is a separate label and does not change the mistake label.
- Real-time and whole-video settings come later.

Rules:
- Answer Q1 and Q2 separately; they do not depend on each other.
- Judge Q1 at the resolution we use (360p). If it would be seen at higher resolution,
  set unsure_label=1 and note "resolution".
- If torn on Q1, pick the more visible option and set unsure_label=1.
- Order errors and missing steps are not labeled here (they need per-video questions).
- A clip with two errors is labeled by its more visible error; put the other error's labels in `note`.

How it connects to the experiment:
- The knowledge levels only supply Q2 (the rule). They cannot fix Q1.
- Perception questions test Q1 directly ("What did the person add: salt or sugar?").
- Expected: seen+obvious caught at low levels; seen+needs_rule improves once the rule appears;
  seen_with_context needs the rule AND context; not_seen stays low at every level.
- Later: a separate "scene knowledge" condition that gives Q1 context
  (e.g. "the jar with the red lid holds salt"), kept apart from the rule levels.

Old tags map roughly: visible -> seen (+ obvious or needs_rule); needs_knowledge -> seen or
seen_with_context + needs_rule; needs_signals -> not_seen + needs_rule.

Four more columns, filled for the clip's labeled (more visible) error; the other error's values go in `note`:
- `required_rule`: the exact line from `knowledge/{task}.yaml` that the mistake breaks, copied word for word
  (without its list number or bullet). `none` if what_should_happen=obvious. `not_in_levels` if it needs a rule
  but no yaml line covers it.
- `rule_first_level`: `3`, `4` or `5`: the lowest level whose text contains that rule (levels are cumulative).
  `none` for obvious mistakes and for `not_in_levels`.
- `required_context`: only when what_happened=seen_with_context: the object or scene fact needed to tell what
  happened, e.g. "the container holds dairy butter, not nut butter". Otherwise `none`.
- `required_measurement`: only when what_happened=not_seen: what has to be measured, e.g. "thickness of the log
  in inches". Otherwise `none`.

Severity (separate from the mistake label; filled for the labeled error, the other error's values go in `note`).
Three evidence columns, each `yes` / `no` / `cant_tell`, judged from the clip plus the rest of the recording
(the review sheets show frames from the clip's end to the finished dish, and the finished dish of each normal
recording: 10_6 is the reference, 10_16 / 10_18 / 10_24 show normal variation).
Principle: judge what is observed in the recording, not what might happen.
- `result_affected`: only the task's end product (the finished dish). Side effects on other objects (mess, dirty
  tools, waste) don't count. Compare the finished dish with the reference frame:
  (1) the dish looks like the reference: `no`.
  (2) the dish differs, but not in a part this mistake touched (including mistakes that never touch the dish):
  `no`.
  (3) the dish differs in the part this mistake touched: `yes` if both checks pass, otherwise `cant_tell`:
  check 3, no other mistake in the recording could explain the difference; check 4, the same difference
  doesn't appear in the normal recordings' finished dishes.
  Also `cant_tell` if the part this mistake touched is not visible enough in the dish to judge. Name the
  difference and the failed check in `note`.
- `later_trouble`: `yes` only if the recording shows (1) a redo of a later step, (2) an extra action not in the
  recipe to deal with the mistake, or (3) a later step visibly failing. The event must be in a step downstream
  of the mistake in the task graph and involve the same object. Fixing the mistake itself doesn't count (that's
  `fixed_later`). Otherwise `no`; `cant_tell` only if the relevant part is unclear. Name the event in `note`.
  Step duration is not a criterion: a slow step can't be attributed to one mistake, and 4 normal recordings
  aren't a fair baseline. The review sheets still print each downstream step's duration / normal median
  (LATER STEPS line, from `scripts/later_step_durations.py`) as evidence of where to look, only.
- `safety_issue`: `yes` if the action itself is visibly risky (injury or contamination), even if nothing bad
  follows.
`severity` is derived from them by `scripts/derive_severity.py`, never typed by hand:
- `critical`: result_affected=yes or safety_issue=yes
- `minor`: only later_trouble=yes
- `harmless`: all three no
- `cant_tell` counts as `no` when computing severity. `has_cant_tell` (1 if any of the three is cant_tell, else 0)
  is derived by the same script; `unsure_label` (doubt about the Q1 label, set by hand) is kept apart from it.
- A severity is *sure* if resolving its cant_tell values either way (each to yes or no) can't change it
  (e.g. safety_issue=yes is critical whatever result_affected is); otherwise it is *from cant_tell*.

Mistakes can compound, so two more columns describe each mistake apart from the others (typed by hand, not derived):
- `potential_severity`: how bad it would be if it were the only mistake in an otherwise normal recording.
  `critical`: alone, the finished dish would be expected to come out wrong (shape, size, filling, ingredient,
  serving), or the action is unsafe. `minor`: alone, it would be expected only to cause a redo or an extra action
  in a later step, with the dish still fine. `harmless`: alone, the dish would be expected to come out fine.
  `cant_tell` if the expected effect can't be judged. It is an expectation from the recipe and the error, not an
  observation; where the same mistake appears in a recording with a normal-looking dish, use that as evidence
  (e.g. knife slicing in 10_31). Name the expected effect in `note`.
- `interacts_with`: the row numbers (data rows of mistake_tags.csv, `;`-separated) of other labeled mistakes in the
  same recording whose expected problem overlaps with this one's (same object or same part of the dish) or makes it
  worse. Symmetric: if row a lists b, row b lists a. Empty if none. Order errors and missing steps have no row;
  they are listed per recording in labels/recording_outcomes.csv.

labels/recording_outcomes.csv, one row per recording: recording_id, normal (yes/no), dish_ok, reason,
excluded_mistakes.
- `dish_ok`: `yes` if the finished dish falls within the variation of the 4 normal recordings' dishes, `no` if it
  visibly falls outside it, `cant_tell` if the dish isn't visible enough. Normal recordings are `yes`.
- `reason`: one line on what the dish shows. `excluded_mistakes`: the recording's missing steps (not in the
  single-clip labels), since they can explain the dish too.

labels/mistake_tags.csv columns: clip, video_id, segment_id, dataset, dataset_error_type,
what_happened, context, what_should_happen, required_rule, rule_first_level, required_context,
required_measurement, result_affected, later_trouble, safety_issue, severity, potential_severity, interacts_with,
unsure_label, has_cant_tell, note, status, old_tag.
`status`: `proposed` (Claude's proposal, not reviewed), `core_checked` (what_happened, what_should_happen and
required_rule reviewed by Zilu; the other columns still proposed), `checked` (the severity columns reviewed too).
`scripts/validate_tags.py` checks allowed values, that each required_rule is a word-for-word yaml line, and
recomputes rule_first_level (`--fix-levels`). Run it after every edit of the file.

## Metrics
Computed by `scripts/evaluate.py`, per knowledge level x step-named mode x mistake label (what_happened x what_should_happen):
- Main: **per-class rates** (mistake rate = share of mistaken clips answered YES; correct rate = share of correct clips answered NO) and **pair accuracy** (share of correct/mistaken pairs of the same step where both clips are answered right). A model that ignores the video answers both clips of a pair the same way and scores 0.
- Secondary: precision, recall, F1 for mistake=YES. Answering YES to everything still gets a high F1, so never report F1 alone.
- Always report the text-only baseline (no video) next to the video results, to measure guessing from the prompt.
- Right-reason catch (`scripts/judge_what.py`, LLM judge of the WHAT line): a caught mistake counts as right-reason if the WHAT names either real error of the clip (any annotated error, when a clip has two).

## Planned code structure
- `scripts/download_{dataset}.sh`
- `scripts/extract_clips.py`: cut step segments from the dataset annotations
- `scripts/prelabel_tags.py`: LLM proposes tags from step descriptions; I verify
- `scripts/run_vlm.py`: model x level x clip, saves raw outputs to `results/`
- `scripts/evaluate.py`
- `slurm/`: sbatch templates

## Working rules for Claude
- Read the dataset's official README and annotation format before writing parsing code; do not guess field names.
- Keep changes small and explain them in plain words.
- Log every run's config (model, level, task, seed) next to its results.
- Ask before deleting or overwriting data.
- Keep `docs/limitations.md` updated: whenever a choice adds an assumption or limits what results can claim,
  add one entry (what, why, where documented) in the same change.

## First tasks
CaptainCook4D (now):
1. Clone the annotations and document them in `docs/captaincook4d_format.md` (confirmed / inferred / unknown).
2. Find the video sizes; ask before downloading any.
3. Count mistake segments per recipe and error type.

EgoPER (blocked): no public download links. Access is by email request to the authors (see the README), and they reply with a OneDrive link that expires after 2 weeks. Do not try to download until I have that link.
1. Done: read the official code and document the annotation.json fields in `docs/egoper_format.md`, marking which details are confirmed and which are still unknown.
2. Blocked on access: download annotation.json, the split files and trim_start_end.txt (no videos yet; ask before downloading videos).
3. Blocked on access: check `docs/egoper_format.md` against the real file and fill in the unknowns (e.g. the action_type code map).
4. Blocked on access: count mistake segments per task and error type.
