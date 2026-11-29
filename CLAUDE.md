# CLAUDE.md

## Project
Study how much, and what kind of, prior knowledge a video-language model (VLM) needs to detect procedural mistakes. Keep the model and videos fixed, vary only the text knowledge in the prompt, and split results by mistake tag.

## How to run things
- Repo: git@github.com:Max-Zhou-7/Mistake-Detection-Knowledge-vs-Vision.git (branch `main`).
- Code is edited here on the laptop, pushed to GitHub, then pulled on Explorer.
- Run cluster commands through SSH: `ssh explorer "cd /projects/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision && <cmd>"`
- PROJECT_ROOT=/projects/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision (the cluster checkout).
- Layout under $PROJECT_ROOT (git-ignored unless noted):
  - `data/`: datasets (e.g. `data/captaincook4d/`, `data/EgoPER/`)
  - `envs/mdkv`: the conda env
  - `cache/`: all caches (`cache/hf` = HF_HOME, `cache/pip`, `cache/conda_pkgs`, `cache/torch`, `cache/xdg`)
  - `logs/<jobname>_<jobid>.log`: Slurm logs
  - `figs/`: figures and frames for checking by eye
- Every sbatch script sources `slurm/env.sh`, which sets these paths and activates the env. By hand: `source ~/.bashrc; conda activate $PROJECT_ROOT/envs/mdkv`.

## Cluster rules (Northeastern Explorer)
- **Only read and write inside $PROJECT_ROOT.** No project files, data, envs or caches anywhere else on Explorer (not /home, /scratch, or other /projects/MCADS folders).
- Never run heavy work on login nodes: no installs, downloads, extraction or model runs. Use `sbatch`, or one-shot `srun -p short ... <command>`.
- Never paste commands after `srun --pty bash`; use batch jobs or one-shot srun.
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
- Expected layout: `$PROJECT_ROOT/data/EgoPER/{task}/trim_videos/` and `frames_10fps/`.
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

Mistake tags (new annotation, stored in `labels/mistake_tags.csv`: dataset, video_id, segment_id, clip, dataset_error_type, tag, unsure, note, status; status is `proposed` until I check a row, then `checked`):
- `visible`: a person with perfect eyesight who has never seen the task could spot it.
- `needs_knowledge`: evidence is on screen, but only wrong if you know the rule; once told the rule, judge from video alone.
- `needs_signals`: even with the rule, cannot judge from frames; needs time, amount, temperature or a hidden state.
- Rules: ask in order; if torn, pick the earlier tag and set unsure=1; omissions default to needs_knowledge.

Control: use paired correct vs mistaken clips of the same step, to check the model uses the video and not just the text.

## Metrics
Computed by `scripts/evaluate.py`, per knowledge level x step-named mode x tag:
- Main: **per-class rates** (mistake rate = share of mistaken clips answered YES; correct rate = share of correct clips answered NO) and **pair accuracy** (share of correct/mistaken pairs of the same step where both clips are answered right). A model that ignores the video answers both clips of a pair the same way and scores 0.
- Secondary: precision, recall, F1 for mistake=YES. Answering YES to everything still gets a high F1, so never report F1 alone.
- Always report the text-only baseline (no video) next to the video results, to measure guessing from the prompt.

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
