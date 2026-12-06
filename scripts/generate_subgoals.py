"""Generate a task's essential conditions (docs/subgoal_prediction_plan.md, approved scope) with a fixed open LLM.

Inputs: the recipe's task graph only (external/captaincook4d_annotations/task_graphs/<recipe>.json: step texts and
order edges), a dish name for the goal line "Make <dish> that is safe to eat.", and a prompt file from prompts/.
No other annotation file is read; error and step-annotation files are refused, so test lists stay blind.

Output, in --run-dir: <recipe>_conditions.yaml (parsed list + metadata), <recipe>_raw.txt (model text),
<recipe>_prompt.txt (filled prompt), config.json. Never overwrites. Greedy decoding, thinking off, batch size 1.

  python scripts/generate_subgoals.py --recipe pinwheels --dish Pinwheels --prompt prompts/subgoal_generator_v1.txt \
      --run-dir results/subgoal_gen_dev_<jobid>
"""
import argparse
import hashlib
import heapq
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

GRAPHS = Path("external/captaincook4d_annotations/task_graphs")
GOAL = "Make {dish} that is safe to eat."
# Files that hold error information or per-recording step labels: never inputs to the generator.
BLOCKED = ("error_annotations", "complete_step_annotations", "step_annotations", "recording_id_step_idx")
# Pinwheels (dev) words that must not appear in the task-generic prompt.
DEV_WORDS = ("pinwheel", "tortilla", "nut butter", "jelly", "floss", "toothpick")
FIELDS = ("id", "condition", "when", "good_enough")


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def load_graph(recipe):
    path = GRAPHS / f"{recipe}.json"
    if any(b in str(path) for b in BLOCKED):
        sys.exit(f"refusing blocked input: {path}")
    g = json.load(open(path))
    steps = {int(k): (v.split("-", 1)[1].strip() if "-" in v else v) for k, v in g["steps"].items()
             if v not in ("START", "END")}
    edges = [(int(a), int(b)) for a, b in g["edges"] if int(a) in steps and int(b) in steps]
    return steps, edges


def topo_order(steps, edges):
    """Kahn's algorithm, smallest step number first among the ready ones (deterministic)."""
    indeg = {s: 0 for s in steps}
    nxt = {s: [] for s in steps}
    for a, b in edges:
        nxt[a].append(b)
        indeg[b] += 1
    ready = [s for s, d in indeg.items() if d == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        s = heapq.heappop(ready)
        order.append(s)
        for b in nxt[s]:
            indeg[b] -= 1
            if indeg[b] == 0:
                heapq.heappush(ready, b)
    if len(order) != len(steps):
        sys.exit("task graph has a cycle")
    return order


def fill_prompt(template, dish, steps, edges):
    order = topo_order(steps, edges)
    return template.format(goal=GOAL.format(dish=dish),
                           steps="\n".join(f"{s}: {steps[s]}" for s in order),
                           edges="\n".join(f"{a} -> {b}" for a, b in sorted(edges)))


def parse(raw, steps):
    """Model text -> list of conditions. Raises ValueError with the reason if it can't be parsed."""
    text = re.sub(r"^```(?:yaml)?\s*|\s*```\s*$", "", raw.strip())
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or not isinstance(data.get("conditions"), list):
        raise ValueError("no top-level 'conditions' list")
    out = []
    for i, c in enumerate(data["conditions"]):
        if not isinstance(c, dict) or any(f not in c for f in FIELDS):
            raise ValueError(f"condition {i} lacks one of {FIELDS}")
        when = str(c["when"]).strip().strip('"').lower()
        if when != "end":
            if not when.isdigit() or int(when) not in steps:
                raise ValueError(f"condition {c['id']}: when={c['when']!r} is not a step number or 'end'")
            when = f"{int(when)} {steps[int(when)]}"
        out.append({"id": str(c["id"]), "condition": str(c["condition"]).strip(), "when": when,
                    "good_enough": str(c["good_enough"]).strip()})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipe", required=True, help="task graph file name without .json, e.g. pinwheels")
    ap.add_argument("--dish", required=True, help="dish name for the goal line, e.g. 'Pinwheels'")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--revision", default="40c069824f4251a91eefaf281ebe4c544efd3e18")
    ap.add_argument("--max-new-tokens", type=int, default=4096)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    template = open(args.prompt).read()
    bad = [w for w in DEV_WORDS if w in template.lower()]
    if bad:
        sys.exit(f"prompt contains dev-task words {bad}: it must be task-generic")
    steps, edges = load_graph(args.recipe)
    prompt = fill_prompt(template, args.dish, steps, edges)

    run = Path(args.run_dir)
    run.mkdir(parents=True, exist_ok=True)
    dest = run / f"{args.recipe}_conditions.yaml"
    if dest.exists():
        sys.exit(f"{dest} exists; never overwritten")
    (run / f"{args.recipe}_prompt.txt").write_text(prompt)

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.manual_seed(args.seed)
    tok = AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    model = AutoModelForCausalLM.from_pretrained(args.model, revision=args.revision, dtype=torch.bfloat16,
                                                 device_map="cuda")
    chat = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                   add_generation_prompt=True, enable_thinking=False)
    inputs = tok([chat], return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
    n_new = out.shape[1] - inputs["input_ids"].shape[1]
    raw = tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    (run / f"{args.recipe}_raw.txt").write_text(raw)

    config = {"recipe": args.recipe, "dish": args.dish, "goal": GOAL.format(dish=args.dish),
              "prompt_file": args.prompt, "prompt_template_sha256": sha256(template),
              "filled_prompt_sha256": sha256(prompt), "model": args.model, "revision": args.revision,
              "decoding": "greedy (do_sample=False), batch size 1", "enable_thinking": False,
              "max_new_tokens": args.max_new_tokens, "new_tokens": int(n_new), "seed": args.seed,
              "torch": torch.__version__, "transformers": transformers.__version__,
              "gpu": torch.cuda.get_device_name(0), "git_commit": git_commit(),
              "raw_sha256": sha256(raw), "made": time.strftime("%Y-%m-%d %H:%M:%S")}
    cfg_path = run / "config.json"
    cfgs = json.load(open(cfg_path)) if cfg_path.exists() else {}
    cfgs[args.recipe] = config
    json.dump(cfgs, open(cfg_path, "w"), indent=2)

    try:
        conds = parse(raw, steps)
    except Exception as e:  # reported as a failure, never fixed by hand
        sys.exit(f"PARSE FAILURE for {args.recipe}: {e} (raw text kept in {run}/{args.recipe}_raw.txt)")
    with open(dest, "w") as fh:
        fh.write(f"# Essential conditions for CaptainCook4D '{args.dish}', generated by scripts/generate_subgoals.py\n"
                 f"# from the task graph only. Never edited by hand. See docs/subgoal_prediction_plan.md.\n")
        yaml.safe_dump({"recipe": args.recipe, "goal": config["goal"], "status": "generated",
                        "generator": f"{args.model}@{args.revision}", "prompt_file": args.prompt,
                        "prompt_template_sha256": config["prompt_template_sha256"],
                        "raw_sha256": config["raw_sha256"], "git_commit": config["git_commit"],
                        "conditions": conds}, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"{args.recipe}: {len(conds)} conditions -> {dest}")


if __name__ == "__main__":
    main()
