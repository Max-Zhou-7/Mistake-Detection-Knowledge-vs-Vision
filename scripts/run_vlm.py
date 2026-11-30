"""Ask a video-language model, for each clip x knowledge level, whether the person made a mistake.

Saves, in results/<run_name>/:
  config.json   model, levels, task, seed, generation settings, git commit, prompt template
  raw.jsonl     one line per (clip, level, condition): full prompt, raw answer, parsed label, ground truth

With --score-logits, nothing is generated: the answer is forced to start with "MISTAKE:" and the next-token
probabilities of YES and NO are saved (p_yes = P(YES) / (P(YES) + P(NO))), for ROC AUC in evaluate.py.

Conditions: "video" (clip + text) and, with --text-only, "text_only" (same text, no video) as the
guessing-from-the-prompt baseline.

Example:
  python scripts/run_vlm.py --manifest data/captaincook4d/clips/manifest.csv \
      --knowledge knowledge/pinwheels.yaml --levels 1 2 3 4 5 --text-only --run-name smoke_pinwheels
"""
import argparse, csv, json, subprocess, time
from pathlib import Path

import torch
import yaml

from answers import parse  # scripts/answers.py

ROOT = Path(__file__).resolve().parents[1]

# Three wordings of the question; only the first sentence changes, the answer format is the same.
# w1 is the wording used in all smoke runs. None of them hints at what kind of mistake to look for.
QUESTION_WORDINGS = {
    "w1": "Did the person make a mistake in this clip?",
    "w2": "Is there an error in what the person does in this clip?",
    "w3": "Watch the person carefully. Did they do anything wrong in this clip?",
}
ANSWER_FORMAT = (
    "Answer in exactly this format, with no other text:\n"
    "MISTAKE: YES or NO\n"
    "WHAT: <if YES, the mistake in one sentence; if NO, write none>"
)
INTRO_VIDEO = "The video shows one step of a person doing a cooking task."
INTRO_TEXT_ONLY = ("A video shows one step of a person doing a cooking task, but you cannot see it. "
                   "Answer from the text alone.")


def knowledge_text(kn, level):
    parts = [kn[f"level{i}"].strip() for i in range(1, level + 1) if kn.get(f"level{i}", "").strip()]
    return "\n\n".join(parts)


STEP_NAMED_FROM_LEVEL = 3  # step names only make sense once the step list is in the prompt


def step_text(kn, level, step_id, description):
    """Which step the clip shows: a short name without numbers at levels 3-4, the full recipe text at level 5."""
    if level >= 5:
        return description.split("-", 1)[-1].strip()  # drop the "Verb-" prefix of CaptainCook4D descriptions
    return kn["step_names"][step_id]


# How the step is named. "statement" was used in run 12238030; "expectation" asks the model to check.
STEP_LINES = {
    "statement": "The step in this clip is: {step}",
    "expectation": "In this clip, the person is supposed to do this step: {step}\nCheck whether they did it correctly.",
}


def build_prompt(kn, level, condition, step=None, step_style="expectation", wording="w1"):
    intro = INTRO_VIDEO if condition == "video" else INTRO_TEXT_ONLY
    ctx = knowledge_text(kn, level)
    step_line = STEP_LINES[step_style].format(step=step) if step else ""
    question = QUESTION_WORDINGS[wording] + "\n" + ANSWER_FORMAT
    return "\n\n".join(p for p in [intro, ctx, step_line, question] if p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--clip-dir", default=None, help="default: folder of the manifest")
    ap.add_argument("--knowledge", required=True)
    ap.add_argument("--levels", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--text-only", action="store_true", help="also run the no-video baseline")
    ap.add_argument("--step-named", choices=["no", "yes", "both"], default="no",
                    help=f"from level {STEP_NAMED_FROM_LEVEL} on, tell the model which step the clip shows")
    ap.add_argument("--wording", choices=sorted(QUESTION_WORDINGS), default="w1")
    ap.add_argument("--step-style", choices=sorted(STEP_LINES), default="expectation",
                    help="wording of the step line (see STEP_LINES)")
    ap.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--max-pixels", type=int, default=640 * 360)
    ap.add_argument("--max-new-tokens", type=int, default=96)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--score-logits", action="store_true",
                    help="force the 'MISTAKE:' prefix and save P(YES) vs P(NO) at the next token instead of generating")
    ap.add_argument("--run-name", required=True)
    args = ap.parse_args()

    from transformers import AutoModelForImageTextToText, AutoProcessor
    from qwen_vl_utils import process_vision_info

    torch.manual_seed(args.seed)
    out_dir = ROOT / "results" / args.run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    clip_dir = Path(args.clip_dir) if args.clip_dir else Path(args.manifest).parent
    kn = yaml.safe_load(open(args.knowledge))
    clips = list(csv.DictReader(open(args.manifest)))
    conditions = ["video"] + (["text_only"] if args.text_only else [])

    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    config = {**vars(args), "task": kn.get("task"), "knowledge_status": kn.get("status"), "git_commit": git,
              "conditions": conditions, "n_clips": len(clips), "decoding": "greedy (do_sample=False)",
              "step_named_from_level": STEP_NAMED_FROM_LEVEL, "step_line_template": STEP_LINES[args.step_style],
              "question": QUESTION_WORDINGS[args.wording] + "\n" + ANSWER_FORMAT, "intro_video": INTRO_VIDEO, "intro_text_only": INTRO_TEXT_ONLY,
              "torch": torch.__version__, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(config, open(out_dir / "config.json", "w"), indent=2)

    model = AutoModelForImageTextToText.from_pretrained(args.model, dtype=torch.bfloat16, device_map="cuda")
    processor = AutoProcessor.from_pretrained(args.model)
    patch = getattr(processor.image_processor, "patch_size", 16)
    # Token ids for the answer word right after "MISTAKE:". Both spellings (with and without a leading space) are
    # summed; the token strings are logged so the choice can be checked, and "mass" records how much probability
    # they cover (should be close to 1).
    answer_ids = {}
    if args.score_logits:
        tok = processor.tokenizer
        for word in ["YES", "NO"]:
            answer_ids[word] = sorted({tok.encode(v, add_special_tokens=False)[0] for v in (" " + word, word)})
        config["answer_token_ids"] = {w: [[i, tok.decode([i])] for i in ids] for w, ids in answer_ids.items()}
        json.dump(config, open(out_dir / "config.json", "w"), indent=2)
        print("answer tokens:", config["answer_token_ids"], flush=True)

    with open(out_dir / "raw.jsonl", "w") as f:
        for clip in clips:
            path = (clip_dir / clip["clip"]).resolve()
            for level in args.levels:
                if level < STEP_NAMED_FROM_LEVEL or args.step_named == "no":
                    named_opts = [False]
                else:
                    named_opts = {"yes": [True], "both": [False, True]}[args.step_named]
                for cond, named in [(c, n) for c in conditions for n in named_opts]:
                    step = step_text(kn, level, int(clip["step_id"]), clip["description"]) if named else None
                    prompt = build_prompt(kn, level, cond, step, args.step_style, args.wording)
                    content = [{"type": "text", "text": prompt}]
                    if cond == "video":
                        content.insert(0, {"type": "video", "video": f"file://{path}",
                                           "fps": args.fps, "max_pixels": args.max_pixels})
                    messages = [{"role": "user", "content": content}]
                    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                    if args.score_logits:
                        text += "MISTAKE:"
                    kw, n_frames = {}, 0
                    if cond == "video":
                        _, videos, video_kwargs = process_vision_info(
                            messages, image_patch_size=patch, return_video_kwargs=True, return_video_metadata=True)
                        videos, metas = zip(*videos)
                        n_frames = int(videos[0].shape[0])
                        kw = dict(videos=list(videos), video_metadata=list(metas), do_resize=False, **video_kwargs)
                    inputs = processor(text=[text], return_tensors="pt", **kw).to(model.device)
                    t0 = time.time()
                    extra = {}
                    if args.score_logits:
                        with torch.no_grad():
                            logp = model(**inputs).logits[0, -1].float().log_softmax(-1)
                        p = {w: float(logp[ids].exp().sum()) for w, ids in answer_ids.items()}
                        top = logp.topk(5)
                        extra = {"p_yes": p["YES"] / (p["YES"] + p["NO"]), "prob_yes": p["YES"], "prob_no": p["NO"],
                                 "mass": p["YES"] + p["NO"],
                                 "top5": [[processor.tokenizer.decode([int(i)]), round(float(v.exp()), 4)]
                                          for v, i in zip(top.values, top.indices)]}
                        answer = f"MISTAKE: {'YES' if extra['p_yes'] >= 0.5 else 'NO'}\nWHAT: (not generated; scored)"
                    else:
                        with torch.no_grad():
                            out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
                        answer = processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0].strip()
                    label, what, format_ok = parse(answer)
                    rec = {"clip": clip["clip"], "recording_id": clip["recording_id"], "step_id": int(clip["step_id"]),
                           "level": level, "wording": args.wording, "condition": cond, "step_named": named, "step_text": step,
                           "step_style": args.step_style if named else None,
                           "model": args.model, "seed": args.seed,
                           "n_frames": n_frames, "n_input_tokens": int(inputs["input_ids"].shape[1]),
                           "seconds": round(time.time() - t0, 2), "prompt": prompt, "raw_answer": answer,
                           "pred_mistake": label, "pred_what": what, "format_ok": format_ok,
                           "gt_mistake": "YES" if clip["has_error"] == "1" else "NO",
                           "gt_tags": clip["error_tags"], "gt_description": clip["error_descriptions"], **extra}
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(f"{clip['clip']:22s} L{level} {cond:9s} {'named' if named else '-----'} gt={rec['gt_mistake']:3s} pred={label} | {answer!r}"
                          + (f" p_yes={extra['p_yes']:.3f} mass={extra['mass']:.3f}" if extra else ""), flush=True)


if __name__ == "__main__":
    main()
