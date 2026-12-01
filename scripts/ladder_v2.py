"""Ladder version 2: state-check questions made from the knowledge text only (design: docs/ladder_v2_design.md).

Nothing here reads the error annotation, except the `coverage` stage, which is an evaluation.

Stages (run in this order; slurm/ladder_v2.sbatch runs them all, then the judge):
  questions  Qwen3-14B writes open questions per step and level (4, 5) from that step's `state_lines` in
             knowledge/{task}.yaml, plus one fixed mishap question per step. Greedy. Output:
             knowledge/{task}_state_questions.yaml (status: proposed, to be checked by hand).
  answer     Qwen3-VL-8B answers every question of a clip's step, on every clip (mistaken and correct alike),
             with video and text-only; short generated answers (--max-new-tokens 24). Same model and video settings
             as run_vlm.py wording 1 (fps 2, max_pixels 640*360, seed 0). Output: results/<run>/answers.jsonl.
  compare    Qwen3-14B gets the rules at level k, the step line, and the Q&A of the questions up to level k (level 4:
             level-4 questions + the mishap question; level 5: also the level-5 ones), with ladder_v3.py's prompt,
             and answers MISTAKE/WHAT. P(YES) from the logits after a forced "MISTAKE:". Conditions: `video` (answers
             given with video) and `text_only` (answers given without video). Output: results/<run>/raw.jsonl, in
             run_vlm.py's format, so evaluate.py, judge_what.py and ladder_table.py work on it.
  coverage   For each mistaken clip of labels/mistake_tags.csv: does any question of its step (levels 4-5 and the
             mishap question) ask about what went wrong? Qwen3-14B, greedy, COVERED / NOT_COVERED + question
             number. Output: results/<run>/coverage.jsonl. This is what the knowledge text can catch at all.

Example:
  python scripts/ladder_v2.py questions --knowledge knowledge/pinwheels.yaml
  python scripts/ladder_v2.py answer --run results/ladder_v2_x --manifest data/captaincook4d/manifests/pinwheels.csv \
      --clip-dir data/captaincook4d/clips --questions knowledge/pinwheels_state_questions.yaml
  python scripts/ladder_v2.py compare --run results/ladder_v2_x --manifest ... --knowledge knowledge/pinwheels.yaml
  python scripts/ladder_v2.py coverage --run results/ladder_v2_x --manifest ... --questions ...
"""
import argparse, csv, json, re, subprocess, sys, time
from pathlib import Path

import torch
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from answers import parse  # noqa: E402
from ladder_v3 import build_prompt  # noqa: E402
from run_vlm import INTRO_TEXT_ONLY, INTRO_VIDEO, QUESTION_WORDINGS, ANSWER_FORMAT, step_text  # noqa: E402
from validate_tags import level_lines, norm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LEVELS = [4, 5]
MISHAP = "Does anything spill, drop, leak or break in this clip?"
LLM = "Qwen/Qwen3-14B"
VLM = "Qwen/Qwen3-VL-8B-Instruct"

GEN_PROMPT = """You write questions for a vision model. It will watch a short video clip of one step of a cooking task and \
answer each question in a few words. Its answers will later be compared with the recipe rules, so the answers must \
show whether each rule was followed. The person in the clip may have done the step wrong: a different tool, \
ingredient, place, direction or count than the rule says.

Step in the clip: {step}
Rule line(s) for this step:
{lines}
{previous}
Write one question for each state in these lines that can be checked by watching this step.
- Never put the expected tool, ingredient, object, place, direction or amount in the question, and don't assume the \
person used it. Ask "What does the person spread with?", not "Is a butter knife used?" or "What does the butter \
knife do?". Ask "What is the tortilla placed on?", not "What is placed on the cutting board?".
- Ask about what can be seen in the clip. Don't ask why something is done or what it prevents.
- Open questions with short answers. No yes/no questions and no multiple choice.
{numbers}- Only ask about this step, and only about what the lines say.
Write only the questions, one per line, with no numbering and no other text."""
NUMBERS_L5 = ("- These lines give numbers. Ask only for the numbers (\"How many ...?\", \"About how far ...?\"), and don't "
              "repeat the questions above.\n")
NUMBERS_L4 = "- Do not ask for numbers or measurements.\n"
PREVIOUS = "Questions already asked for this step (don't repeat them):\n{qs}\n"

ANSWER_PROMPT = "Answer this question about what the person does in the clip, in a few words.\n{question}"

COVER_PROMPT = """A vision model will be asked these questions about a video clip of one cooking step:
{questions}

Step: {step}
What actually went wrong in this clip (from the dataset annotation): {truth}

Does any of the questions ask about the thing that went wrong, so that a correct answer to it would reveal this \
mistake? Answer in exactly this format, with no other text:
COVERAGE: COVERED or NOT_COVERED
QUESTION: <the number of the question that covers it, or none>"""


def git_commit():
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def load_llm(name):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.bfloat16, device_map="cuda")
    return tok, model


def llm_generate(tok, model, prompt, max_new_tokens):
    text = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    inputs = tok([text], return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    return text, tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def step_questions(qs, step_id, level):
    """Questions a clip of this step gets at this level: level-4 ones, plus level-5 ones at level 5, plus the mishap one."""
    s = qs["steps"].get(step_id, {})
    return [q for lv in LEVELS if lv <= level for q in s.get(lv, [])] + [MISHAP]


def cmd_questions(args):
    kn = yaml.safe_load(open(args.knowledge))
    for sid, by_level in kn["state_lines"].items():  # every state line must be a word-for-word line of its level
        for lv, lines in by_level.items():
            have = set(level_lines(kn[f"level{lv}"]))
            for line in lines:
                if norm(line) not in have:
                    sys.exit(f"state_lines {sid} level {lv}: not a line of level{lv}: {line!r}")
    tok, model = load_llm(args.model)
    out = {"task": kn["task"], "status": "proposed", "generator": args.model, "decoding": "greedy, thinking off",
           "git_commit": git_commit(), "made": time.strftime("%Y-%m-%d %H:%M:%S"), "mishap_question": MISHAP,
           "prompt_template": GEN_PROMPT, "steps": {}, "raw": {}}
    for sid, by_level in kn["state_lines"].items():
        for lv in LEVELS:
            if not by_level.get(lv):
                continue
            prev = out["steps"].get(sid, {}).get(4, []) if lv == 5 else []
            prompt = GEN_PROMPT.format(step=kn["step_names"][sid], lines="\n".join(f"- {l}" for l in by_level[lv]),
                                       numbers=NUMBERS_L5 if lv == 5 else NUMBERS_L4,
                                       previous=PREVIOUS.format(qs="\n".join(f"- {q}" for q in prev)) if prev else "")
            _, raw = llm_generate(tok, model, prompt, 200)
            qs = [re.sub(r"^\s*(?:\d+[.)]\s*|[-*]\s*)", "", l).strip() for l in raw.splitlines()]
            qs = [q for q in qs if q.endswith("?")]
            out["steps"].setdefault(sid, {})[lv] = qs
            out["raw"][f"{sid}_L{lv}"] = raw
            print(f"{sid} L{lv}: {qs}", flush=True)
    dest = Path(args.out or str(Path(args.knowledge).with_suffix("")) + "_state_questions.yaml")
    with open(dest, "w") as fh:
        fh.write("# Ladder version 2 state-check questions, generated by scripts/ladder_v2.py questions from the\n"
                 "# state_lines in the knowledge yaml (no error descriptions). status: proposed -> checked by hand.\n")
        yaml.safe_dump(out, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"-> {dest}")


def cmd_answer(args):
    from transformers import AutoModelForImageTextToText, AutoProcessor
    from qwen_vl_utils import process_vision_info

    torch.manual_seed(args.seed)
    qs = yaml.safe_load(open(args.questions))
    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    clips = list(csv.DictReader(open(args.manifest)))
    clip_dir = Path(args.clip_dir)
    model = AutoModelForImageTextToText.from_pretrained(args.model, dtype=torch.bfloat16, device_map="cuda")
    processor = AutoProcessor.from_pretrained(args.model)
    patch = getattr(processor.image_processor, "patch_size", 16)
    cfg = {"stage": "answer", **vars(args), "git_commit": git_commit(), "questions_status": qs.get("status"),
           "answer_prompt": ANSWER_PROMPT, "intro_video": INTRO_VIDEO, "intro_text_only": INTRO_TEXT_ONLY,
           "decoding": "greedy (do_sample=False)", "torch": torch.__version__,
           "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(cfg, open(run / "config_answer.json", "w"), indent=2, default=str)
    text_only = {}  # (step, question) -> answer: without video the prompt is the same for every clip of a step
    with open(run / "answers.jsonl", "w") as f:
        for c in clips:
            path = (clip_dir / c["clip"]).resolve()
            for q in step_questions(qs, int(c["step_id"]), max(LEVELS)):
                for cond in ("video", "text_only"):
                    if cond == "text_only" and (c["step_id"], q) in text_only:
                        f.write(json.dumps({**text_only[(c["step_id"], q)], "clip": c["clip"], "recording_id": c["recording_id"],
                                            "gt_mistake": "YES" if c["has_error"] == "1" else "NO"}) + "\n")
                        continue
                    prompt = (INTRO_VIDEO if cond == "video" else INTRO_TEXT_ONLY) + "\n\n" + ANSWER_PROMPT.format(question=q)
                    content = [{"type": "text", "text": prompt}]
                    if cond == "video":
                        content.insert(0, {"type": "video", "video": f"file://{path}", "fps": args.fps,
                                           "max_pixels": args.max_pixels})
                    messages = [{"role": "user", "content": content}]
                    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                    kw = {}
                    if cond == "video":
                        _, videos, video_kwargs = process_vision_info(
                            messages, image_patch_size=patch, return_video_kwargs=True, return_video_metadata=True)
                        videos, metas = zip(*videos)
                        kw = dict(videos=list(videos), video_metadata=list(metas), do_resize=False, **video_kwargs)
                    inputs = processor(text=[text], return_tensors="pt", **kw).to(model.device)
                    with torch.no_grad():
                        out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
                    ans = processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0].strip()
                    rec = {"clip": c["clip"], "recording_id": c["recording_id"], "step_id": int(c["step_id"]),
                           "condition": cond, "question": q, "answer": ans, "prompt": prompt,
                           "gt_mistake": "YES" if c["has_error"] == "1" else "NO"}
                    if cond == "text_only":
                        text_only[(c["step_id"], q)] = rec
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(f"{c['clip']:22s} {cond:9s} | {q[:50]:50s} | {ans!r}", flush=True)


def cmd_compare(args):
    torch.manual_seed(args.seed)
    kn = yaml.safe_load(open(args.knowledge))
    qs = yaml.safe_load(open(args.questions))
    run = Path(args.run)
    clips = {c["clip"]: c for c in csv.DictReader(open(args.manifest))}
    ans = {}
    for l in open(run / "answers.jsonl"):
        a = json.loads(l)
        ans[(a["clip"], a["condition"], a["question"])] = a["answer"]
    tok, model = load_llm(args.model)
    yes_no = {w: sorted({tok.encode(v, add_special_tokens=False)[0] for v in (" " + w, w)}) for w in ["YES", "NO"]}
    cfg = {"stage": "compare", **vars(args), "task": kn.get("task"), "knowledge_status": kn.get("status"),
           "questions_status": qs.get("status"), "git_commit": git_commit(), "wording": "w1",
           "step_style": "expectation", "conditions": ["video", "text_only"], "levels": LEVELS,
           "question": QUESTION_WORDINGS["w1"] + "\n" + ANSWER_FORMAT, "decoding": "greedy (do_sample=False)",
           "answer_token_ids": {w: [[i, tok.decode([i])] for i in ids] for w, ids in yes_no.items()},
           "enable_thinking": False, "torch": torch.__version__, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(cfg, open(run / "config.json", "w"), indent=2, default=str)  # evaluate.py reads config.json
    with open(run / "raw.jsonl", "w") as f:
        for name in sorted(clips, key=lambda c: (clips[c]["recording_id"], c)):
            clip = clips[name]
            for level in LEVELS:
                step = step_text(kn, level, int(clip["step_id"]), clip["description"])
                questions = step_questions(qs, int(clip["step_id"]), level)
                for cond in ("video", "text_only"):
                    prompt = build_prompt(kn, level, step, [(q, ans[(name, cond, q)]) for q in questions])
                    text = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                                   add_generation_prompt=True, enable_thinking=False)
                    with torch.no_grad():
                        pre = tok([text + "MISTAKE:"], return_tensors="pt").to(model.device)
                        logp = model(**pre).logits[0, -1].float().log_softmax(-1)
                        pr = {w: float(logp[ids].exp().sum()) for w, ids in yes_no.items()}
                        inputs = tok([text], return_tensors="pt").to(model.device)
                        out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
                    answer = tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                    label, what, format_ok = parse(answer)
                    rec = {"clip": name, "recording_id": clip["recording_id"], "step_id": int(clip["step_id"]),
                           "level": level, "wording": "w1", "condition": cond, "step_named": True, "step_text": step,
                           "step_style": "expectation", "model": args.model, "seed": args.seed,
                           "n_questions": len(questions), "prompt": prompt, "raw_answer": answer,
                           "pred_mistake": label, "pred_what": what, "format_ok": format_ok,
                           "p_yes": pr["YES"] / (pr["YES"] + pr["NO"]), "mass": pr["YES"] + pr["NO"],
                           "gt_mistake": "YES" if clip["has_error"] == "1" else "NO",
                           "gt_tags": clip["error_tags"], "gt_description": clip["error_descriptions"]}
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(f"{name:22s} L{level} {cond:9s} gt={rec['gt_mistake']:3s} pred={label} "
                          f"p_yes={rec['p_yes']:.3f} | {answer!r}", flush=True)


def cmd_coverage(args):
    qs = yaml.safe_load(open(args.questions))
    clips = {c["clip"]: c for c in csv.DictReader(open(args.manifest))}
    tags = list(csv.DictReader(open(args.tags)))
    tok, model = load_llm(args.model)
    run = Path(args.run)
    with open(run / "coverage.jsonl", "w") as f:
        for n, t in enumerate(tags, 1):
            c = clips[t["clip"]]
            questions = step_questions(qs, int(c["step_id"]), max(LEVELS))
            prompt = COVER_PROMPT.format(questions="\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1)),
                                         step=c["description"].split("-", 1)[-1].strip(),
                                         truth=c["error_descriptions"])
            _, raw = llm_generate(tok, model, prompt, 32)
            m = re.search(r"COVERAGE:\s*(NOT_COVERED|COVERED)", raw)
            q = re.search(r"QUESTION:\s*(\d+)", raw)
            rec = {"row": n, "clip": t["clip"], "covered": (m.group(1) == "COVERED") if m else None,
                   "question": questions[int(q.group(1)) - 1] if q and 0 < int(q.group(1)) <= len(questions) else None,
                   "what_happened": t["what_happened"], "what_should_happen": t["what_should_happen"],
                   "rule_first_level": t["rule_first_level"], "truth": c["error_descriptions"], "raw": raw,
                   "model": args.model, "prompt": prompt}
            f.write(json.dumps(rec) + "\n")
            print(f"row {n:2d} {t['clip']:22s} {rec['covered']} | {rec['question']}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="stage", required=True)
    p = sub.add_parser("questions")
    p.add_argument("--knowledge", required=True)
    p.add_argument("--out")
    p.add_argument("--model", default=LLM)
    p = sub.add_parser("answer")
    for a in ("--run", "--manifest", "--clip-dir", "--questions"):
        p.add_argument(a, required=True)
    p.add_argument("--model", default=VLM)
    p.add_argument("--fps", type=float, default=2.0)
    p.add_argument("--max-pixels", type=int, default=640 * 360)
    p.add_argument("--max-new-tokens", type=int, default=24)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("compare")
    for a in ("--run", "--manifest", "--knowledge", "--questions"):
        p.add_argument(a, required=True)
    p.add_argument("--model", default=LLM)
    p.add_argument("--max-new-tokens", type=int, default=96)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("coverage")
    for a in ("--run", "--manifest", "--questions"):
        p.add_argument(a, required=True)
    p.add_argument("--tags", default="labels/mistake_tags.csv")
    p.add_argument("--model", default=LLM)
    args = ap.parse_args()
    {"questions": cmd_questions, "answer": cmd_answer, "compare": cmd_compare, "coverage": cmd_coverage}[args.stage](args)


if __name__ == "__main__":
    main()
