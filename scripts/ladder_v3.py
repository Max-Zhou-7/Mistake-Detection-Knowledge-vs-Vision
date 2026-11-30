"""Ladder version 3 (upper bound): perception answers + rules -> text-only LLM decides. Saves results/<run_name>/.

For each clip with perception items (run_perception.py output) and each level in --levels, a text-only LLM gets:
the knowledge text for that level (knowledge/{task}.yaml, cumulative), the step the clip shows (short name at
levels 3-4, full recipe text at level 5, as in run_vlm.py), and the clip's perception questions with an answer.
It answers with the same question and two-line format as run_vlm.py (wording w1).

Conditions (same prompt, only the answers differ):
  perc_model  the video model's answer (pred_answer, video condition of the perception run)
  perc_true   the true answer (right_answer): perfect perception, so this measures the comparison step alone

Caveats: the perception questions were written knowing each mistaken clip's error, so both conditions are
optimistic. Mistaken clips have one question (their own); correct clips have every question of their step.

Scoring: P(YES) from the next-token logits after a forced "MISTAKE:" (YES/NO tokens, with and without a space),
and a greedy generated answer for the label and WHAT. Output fields match run_vlm.py, so evaluate.py and
judge_what.py (--conditions perc_model perc_true) work on it. step_named=True, step_style=expectation.

Example:
  python scripts/ladder_v3.py --perception results/perception_pinwheels_qwen3vl8b_12244768 \
      --manifest data/captaincook4d/manifests/pinwheels.csv --knowledge knowledge/pinwheels.yaml --run-name ladder_v3
"""
import argparse, collections, csv, json, subprocess, sys, time
from pathlib import Path

import torch
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from answers import parse  # noqa: E402
from run_vlm import ANSWER_FORMAT, QUESTION_WORDINGS, STEP_LINES, knowledge_text, step_text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INTRO = ("A person is doing one step of a cooking task. You cannot see the video. A vision model watched the clip "
         "and answered questions about what the person did; its answers may be wrong.")


def build_prompt(kn, level, step, qa, wording="w1"):
    obs = "Questions about the clip, with the vision model's answers:\n" + "\n".join(
        f"- Q: {q}\n  A: {a}" for q, a in qa)
    parts = [INTRO, knowledge_text(kn, level), STEP_LINES["expectation"].format(step=step), obs,
             QUESTION_WORDINGS[wording] + "\n" + ANSWER_FORMAT]
    return "\n\n".join(p for p in parts if p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--perception", required=True, help="results/<perception run>")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--knowledge", required=True)
    ap.add_argument("--levels", type=int, nargs="+", default=[3, 4, 5])
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--max-new-tokens", type=int, default=96)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--run-name", required=True)
    args = ap.parse_args()

    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(args.seed)
    out_dir = ROOT / "results" / args.run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    kn = yaml.safe_load(open(args.knowledge))
    clips = {c["clip"]: c for c in csv.DictReader(open(args.manifest))}
    items = collections.defaultdict(list)  # clip -> perception records (video condition)
    for l in open(Path(args.perception) / "raw.jsonl"):
        p = json.loads(l)
        if p["condition"] == "video":
            items[p["clip"]].append(p)
    no_item = sorted(set(clips) - set(items))

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16, device_map="cuda")
    yes_no = {w: sorted({tok.encode(v, add_special_tokens=False)[0] for v in (" " + w, w)}) for w in ["YES", "NO"]}

    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    config = {**vars(args), "task": kn.get("task"), "knowledge_status": kn.get("status"), "git_commit": git,
              "wording": "w1", "step_style": "expectation", "conditions": ["perc_model", "perc_true"],
              "n_clips": len(items), "clips_without_perception_item": no_item, "intro": INTRO,
              "question": QUESTION_WORDINGS["w1"] + "\n" + ANSWER_FORMAT, "decoding": "greedy (do_sample=False)",
              "answer_token_ids": {w: [[i, tok.decode([i])] for i in ids] for w, ids in yes_no.items()},
              "enable_thinking": False, "torch": torch.__version__, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(config, open(out_dir / "config.json", "w"), indent=2)
    print(f"{len(items)} clips with perception items; {len(no_item)} without (left out)", flush=True)

    def chat(prompt):
        return tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                       add_generation_prompt=True, enable_thinking=False)

    with open(out_dir / "raw.jsonl", "w") as f:
        for clip_name in sorted(items, key=lambda c: (clips[c]["recording_id"], c)):
            clip, percs = clips[clip_name], items[clip_name]
            for level in args.levels:
                step = step_text(kn, level, int(clip["step_id"]), clip["description"])
                for cond, field in [("perc_model", "pred_answer"), ("perc_true", "right_answer")]:
                    prompt = build_prompt(kn, level, step, [(p["question"], p[field]) for p in percs])
                    text = chat(prompt)
                    with torch.no_grad():
                        pre = tok([text + "MISTAKE:"], return_tensors="pt").to(model.device)
                        logp = model(**pre).logits[0, -1].float().log_softmax(-1)
                        pr = {w: float(logp[ids].exp().sum()) for w, ids in yes_no.items()}
                        inputs = tok([text], return_tensors="pt").to(model.device)
                        out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
                    answer = tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                    label, what, format_ok = parse(answer)
                    rec = {"clip": clip_name, "recording_id": clip["recording_id"], "step_id": int(clip["step_id"]),
                           "level": level, "wording": "w1", "condition": cond, "step_named": True, "step_text": step,
                           "step_style": "expectation", "model": args.model, "seed": args.seed,
                           "n_questions": len(percs), "perception_correct": [p["correct"] for p in percs],
                           "prompt": prompt, "raw_answer": answer, "pred_mistake": label, "pred_what": what,
                           "format_ok": format_ok, "p_yes": pr["YES"] / (pr["YES"] + pr["NO"]),
                           "mass": pr["YES"] + pr["NO"],
                           "gt_mistake": "YES" if clip["has_error"] == "1" else "NO",
                           "gt_tags": clip["error_tags"], "gt_description": clip["error_descriptions"]}
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(f"{clip_name:22s} L{level} {cond:10s} gt={rec['gt_mistake']:3s} pred={label} "
                          f"p_yes={rec['p_yes']:.3f} mass={rec['mass']:.3f} | {answer!r}", flush=True)


if __name__ == "__main__":
    main()
