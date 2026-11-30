"""Ask a text LLM whether each WHAT line names the real mistake. Writes results/<run>/judgments.jsonl.

Only caught mistakes are judged: video condition, mistaken clip (gt YES), answered YES. Identical (clip, WHAT)
pairs are judged once. The judge sees the step, the dataset's error description(s) and the WHAT line, and answers
MATCH (names the real mistake), PARTIAL (right step/object or part of it, but vague or incomplete) or WRONG.

The judge is a different, larger, text-only model than the one being judged (default Qwen3-14B, thinking off;
same Qwen family, so not fully independent), with greedy decoding, so verdicts are reproducible. evaluate.py --judgments uses the file for right-reason catch rates.

Example:
  python scripts/judge_what.py results/pinwheels_qwen3vl8b_w1_12239243
"""
import argparse, json, re, sys, time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from answers import parse  # noqa: E402

JUDGE_PROMPT = """You are checking whether a model correctly identified a mistake in a cooking video clip.

Step the person was doing: {step}
True mistake(s), from the dataset annotation: {truth}
Model's description of the mistake: {what}

Does the model's description name the true mistake?
- MATCH: it names the true mistake (same action or object and the same problem), even in different words.
- PARTIAL: it points at the right object or action but the problem is vague, incomplete, or only partly right.
- WRONG: it describes a different problem, or something that did not happen.
If several true mistakes are listed, judge against the one the description is closest to.

Answer in exactly this format:
VERDICT: MATCH or PARTIAL or WRONG
REASON: <one sentence>"""


def items_to_judge(run_dir, conditions=("video",)):
    rows = [json.loads(l) for l in open(Path(run_dir) / "raw.jsonl")]
    seen, out = set(), []
    for r in rows:
        label, what, _ = parse(r["raw_answer"])
        if r["condition"] not in conditions or r["gt_mistake"] != "YES" or label != "YES":
            continue
        key = (r["clip"], what or "")
        if key not in seen:
            seen.add(key)
            out.append({"clip": r["clip"], "recording_id": r["recording_id"], "step_id": r["step_id"],
                        "step": None, "pred_what": what or "",
                        "gt_tags": r["gt_tags"], "gt_description": r["gt_description"]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", help="results/<run> folder")
    ap.add_argument("--manifest", default="data/captaincook4d/manifests/pinwheels.csv", help="for the step text")
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--max-new-tokens", type=int, default=80)
    ap.add_argument("--conditions", nargs="+", default=["video"],
                    help="which conditions to judge (ladder_v3.py runs use perc_model and perc_true)")
    args = ap.parse_args()

    import csv
    from transformers import AutoModelForCausalLM, AutoTokenizer

    steps = {r["clip"]: r["description"].split("-", 1)[-1].strip() for r in csv.DictReader(open(args.manifest))}
    items = items_to_judge(args.run, args.conditions)
    print(f"{len(items)} unique (clip, WHAT) pairs to judge", flush=True)

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16, device_map="cuda")
    out_path = Path(args.run) / "judgments.jsonl"
    meta = {"judge_model": args.model, "decoding": "greedy", "enable_thinking": False, "prompt_template": JUDGE_PROMPT,
            "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(meta, open(Path(args.run) / "judge_config.json", "w"), indent=2)
    with open(out_path, "w") as f:
        for it in items:
            it["step"] = steps[it["clip"]]
            prompt = JUDGE_PROMPT.format(step=it["step"], truth=it["gt_description"], what=it["pred_what"])
            text = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
            inputs = tok([text], return_tensors="pt").to(model.device)
            with torch.no_grad():
                out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
            ans = tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
            m = re.search(r"VERDICT:\s*(MATCH|PARTIAL|WRONG)", ans, re.I)
            r = re.search(r"REASON:\s*(.*)", ans, re.I)
            it.update(verdict=m.group(1).upper() if m else None, reason=r.group(1).strip() if r else "",
                      judge_raw=ans, judge_model=args.model)
            f.write(json.dumps(it) + "\n")
            f.flush()
            print(f"{it['clip']:22s} {it['verdict']} | {it['pred_what'][:70]!r} vs {it['gt_description'][:50]!r}", flush=True)


if __name__ == "__main__":
    main()
