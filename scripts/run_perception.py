"""Perception questions (test Q1, "what happened", see CLAUDE.md "Mistake labels"). Saves results/<run_name>/.

Items, from labels/perception_questions.csv and the clip manifest:
  - each mistaken clip gets its own question; the right answer is `answer` (what the person really did);
  - each correct clip gets every distinct question of its step; the right answer is `recipe_answer`
    (assumed from the recipe, not annotated). Steps with no question give their correct clips no item.
No recipe or knowledge text is given: only the intro, the question and the lettered options.
Conditions: video, and with --text-only the same prompt without video (guessing baseline).

Scoring: the answer is forced to start with "ANSWER:", and the next-token probabilities of the option letters are
read (with and without a leading space); the predicted option is the most likely letter. Nothing is generated, so
there are no parse failures. Same model and video settings as run_vlm.py (fps 2, max_pixels 640*360, seed 0).

Example:
  python scripts/run_perception.py --manifest data/captaincook4d/manifests/pinwheels.csv \
      --clip-dir data/captaincook4d/clips --text-only --run-name perception_pinwheels
"""
import argparse, csv, json, subprocess, sys, time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_vlm import INTRO_TEXT_ONLY, INTRO_VIDEO  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LETTERS = "ABCD"
QUESTION_TEMPLATE = ("Answer this question about what the person does in the clip.\n{question}\n{options}\n"
                     "Answer with the letter of one option, in this format:\nANSWER: <letter>")


def build_items(manifest, questions):
    by_step = {}
    for q in questions:  # first row of each (step, question) fixes the option order used on correct clips
        sid = int(q["clip"].split("_step")[1].split("_")[0])
        by_step.setdefault(sid, {}).setdefault(q["question"], q)
    own = {q["clip"]: q for q in questions}
    items = []
    for c in manifest:
        if c["has_error"] == "1":
            if c["clip"] in own:
                q = own[c["clip"]]
                items.append((c, q, q["answer"]))
        else:
            for q in by_step.get(int(c["step_id"]), {}).values():
                items.append((c, q, q["recipe_answer"]))
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--clip-dir", default=None)
    ap.add_argument("--questions", default="labels/perception_questions.csv")
    ap.add_argument("--text-only", action="store_true")
    ap.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--max-pixels", type=int, default=640 * 360)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--run-name", required=True)
    args = ap.parse_args()

    from transformers import AutoModelForImageTextToText, AutoProcessor
    from qwen_vl_utils import process_vision_info

    torch.manual_seed(args.seed)
    out_dir = ROOT / "results" / args.run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    clip_dir = Path(args.clip_dir) if args.clip_dir else Path(args.manifest).parent
    items = build_items(list(csv.DictReader(open(args.manifest))), list(csv.DictReader(open(args.questions))))
    conditions = ["video"] + (["text_only"] if args.text_only else [])

    model = AutoModelForImageTextToText.from_pretrained(args.model, dtype=torch.bfloat16, device_map="cuda")
    processor = AutoProcessor.from_pretrained(args.model)
    tok = processor.tokenizer
    patch = getattr(processor.image_processor, "patch_size", 16)
    letter_ids = {L: sorted({tok.encode(v, add_special_tokens=False)[0] for v in (" " + L, L)}) for L in LETTERS}

    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    config = {**vars(args), "git_commit": git, "n_items": len(items), "conditions": conditions,
              "question_template": QUESTION_TEMPLATE, "intro_video": INTRO_VIDEO, "intro_text_only": INTRO_TEXT_ONLY,
              "scoring": "forced 'ANSWER:' prefix, argmax over option-letter tokens",
              "letter_token_ids": {L: [[i, tok.decode([i])] for i in ids] for L, ids in letter_ids.items()},
              "torch": torch.__version__, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(config, open(out_dir / "config.json", "w"), indent=2)
    print(f"{len(items)} items x {len(conditions)} conditions; letter tokens {config['letter_token_ids']}", flush=True)

    with open(out_dir / "raw.jsonl", "w") as f:
        for clip, q, right in items:
            opts = [o.strip() for o in q["options"].split("|")]
            letters = LETTERS[:len(opts)]
            gt_letter = letters[opts.index(right)]
            question = QUESTION_TEMPLATE.format(question=q["question"],
                                                options="\n".join(f"{L}. {o}" for L, o in zip(letters, opts)))
            path = (clip_dir / clip["clip"]).resolve()
            for cond in conditions:
                prompt = (INTRO_VIDEO if cond == "video" else INTRO_TEXT_ONLY) + "\n\n" + question
                content = [{"type": "text", "text": prompt}]
                if cond == "video":
                    content.insert(0, {"type": "video", "video": f"file://{path}", "fps": args.fps,
                                       "max_pixels": args.max_pixels})
                messages = [{"role": "user", "content": content}]
                text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True) + "ANSWER:"
                kw = {}
                if cond == "video":
                    _, videos, video_kwargs = process_vision_info(
                        messages, image_patch_size=patch, return_video_kwargs=True, return_video_metadata=True)
                    videos, metas = zip(*videos)
                    kw = dict(videos=list(videos), video_metadata=list(metas), do_resize=False, **video_kwargs)
                inputs = processor(text=[text], return_tensors="pt", **kw).to(model.device)
                with torch.no_grad():
                    logp = model(**inputs).logits[0, -1].float().log_softmax(-1)
                probs = {L: float(logp[letter_ids[L]].exp().sum()) for L in letters}
                pred = max(probs, key=probs.get)
                rec = {"clip": clip["clip"], "recording_id": clip["recording_id"], "step_id": int(clip["step_id"]),
                       "gt_mistake": "YES" if clip["has_error"] == "1" else "NO", "condition": cond,
                       "question": q["question"], "options": opts, "right_answer": right, "gt_letter": gt_letter,
                       "pred_letter": pred, "pred_answer": opts[letters.index(pred)], "correct": pred == gt_letter,
                       "probs": probs, "mass": sum(probs.values()), "chance": 1 / len(opts),
                       "what_happened": q["what_happened"] if clip["has_error"] == "1" else "",
                       "model": args.model, "seed": args.seed, "prompt": prompt}
                f.write(json.dumps(rec) + "\n")
                f.flush()
                print(f"{clip['clip']:22s} {cond:9s} gt={gt_letter} pred={pred} ok={rec['correct']!s:5s} "
                      f"mass={rec['mass']:.3f} | {q['question'][:50]}", flush=True)


if __name__ == "__main__":
    main()
