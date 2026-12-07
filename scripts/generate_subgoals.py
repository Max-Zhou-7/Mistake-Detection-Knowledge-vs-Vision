"""Generate a task's essential conditions (docs/subgoal_prediction_plan.md, approved scope) with a fixed open LLM.

Inputs: the recipe's task graph only (for Method B prompts, plus <mistakes-dir>/<recipe>_half<h>_mistakes.txt, h = 1 or --mistakes-halves; see
docs/small_test.md) (external/captaincook4d_annotations/task_graphs/<recipe>.json: step texts and
order edges), a dish name for the goal line "Make <dish> that is safe to eat.", and a prompt file from prompts/.
No other annotation file is read; error and step-annotation files are refused, so test lists stay blind.

Output, in --run-dir, per <recipe>__<prompt stem>: _conditions.yaml (parsed list + metadata), _raw.txt (model
text), _prompt.txt (filled prompt); config.json keyed by the same stem. Never overwrites. Greedy decoding, thinking off, batch size 1.

  python scripts/generate_subgoals.py --recipes pinwheels:Pinwheels --prompts prompts/subgoal_generator_v2.txt \
      --run-dir results/subgoal_gen_dev_<jobid>
The model is loaded once (loading from /projects takes up to ~50 min) and run on every recipe x prompt.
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


def fill_prompt(template, dish, steps, edges, mistakes=""):
    order = topo_order(steps, edges)
    return template.format(goal=GOAL.format(dish=dish), mistakes=mistakes.rstrip("\n"),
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


def generate(tok, model, prompt, max_new_tokens):
    import torch
    chat = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                   add_generation_prompt=True, enable_thinking=False)
    inputs = tok([chat], return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    n_in = inputs["input_ids"].shape[1]
    return tok.decode(out[0, n_in:], skip_special_tokens=True).strip(), int(out.shape[1] - n_in)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipes", nargs="+", required=True,
                    help="<task graph name>:<dish name>, e.g. pinwheels:Pinwheels; '_' in the dish name = space")
    ap.add_argument("--prompts", nargs="+", required=True, help="prompt files; every recipe runs with every prompt")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--revision", default="40c069824f4251a91eefaf281ebe4c544efd3e18")
    ap.add_argument("--max-new-tokens", type=int, default=6144)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mistakes-dir", help="for prompts with {mistakes}: reads <dir>/<recipe>_half1_mistakes.txt "
                    "(docs/small_test.md, Method B)")
    ap.add_argument("--mistakes-halves", nargs="+", choices=["1", "2"],
                    help="two-fold small test: run each {mistakes} prompt once per half, reading "
                    "<dir>/<recipe>_half<h>_mistakes.txt, output stem suffix __fromhalf<h>. Omitted: half 1, no suffix")
    args = ap.parse_args()

    run = Path(args.run_dir)
    run.mkdir(parents=True, exist_ok=True)
    jobs = []  # (recipe, dish, prompt file, template, steps, filled prompt, output stem)
    for pf in args.prompts:
        template = open(pf).read()
        bad = [w for w in DEV_WORDS if w in template.lower()]
        if bad:
            sys.exit(f"{pf} contains dev-task words {bad}: prompts must be task-generic")
        for pair in args.recipes:
            recipe, dish = pair.split(":", 1)
            dish = dish.replace("_", " ")
            steps, edges = load_graph(recipe)
            if "{mistakes}" not in template:
                variants = [(f"{recipe}__{Path(pf).stem}", None)]
            elif not args.mistakes_dir:
                sys.exit(f"{pf} needs --mistakes-dir")
            elif args.mistakes_halves:
                variants = [(f"{recipe}__{Path(pf).stem}__fromhalf{h}", h) for h in args.mistakes_halves]
            else:
                variants = [(f"{recipe}__{Path(pf).stem}", "1")]
            for stem, h in variants:
                if (run / f"{stem}_conditions.yaml").exists():
                    sys.exit(f"{run / stem}_conditions.yaml exists; never overwritten")
                mistakes, mpath = "", None
                if h:
                    mpath = Path(args.mistakes_dir) / f"{recipe}_half{h}_mistakes.txt"
                    if any(b in str(mpath) for b in BLOCKED):
                        sys.exit(f"refusing blocked input: {mpath}")
                    mistakes = mpath.read_text()
                jobs.append((recipe, dish, pf, template, steps, fill_prompt(template, dish, steps, edges, mistakes),
                             stem, mpath, sha256(mistakes) if mpath else None))

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.manual_seed(args.seed)
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    model = AutoModelForCausalLM.from_pretrained(args.model, revision=args.revision, dtype=torch.bfloat16,
                                                 device_map="cuda")
    print(f"model loaded in {time.time() - t0:.0f} s", flush=True)

    cfg_path = run / "config.json"
    failures = 0
    for recipe, dish, pf, template, steps, prompt, stem, mpath, msha in jobs:
        (run / f"{stem}_prompt.txt").write_text(prompt)
        torch.manual_seed(args.seed)
        raw, n_new = generate(tok, model, prompt, args.max_new_tokens)
        (run / f"{stem}_raw.txt").write_text(raw)
        config = {"recipe": recipe, "dish": dish, "goal": GOAL.format(dish=dish),
                  "prompt_file": pf, "prompt_template_sha256": sha256(template),
                  "filled_prompt_sha256": sha256(prompt), "model": args.model, "revision": args.revision,
                  "decoding": "greedy (do_sample=False), batch size 1", "enable_thinking": False,
                  "max_new_tokens": args.max_new_tokens, "new_tokens": n_new, "seed": args.seed,
                  "torch": torch.__version__, "transformers": transformers.__version__,
                  "gpu": torch.cuda.get_device_name(0), "git_commit": git_commit(),
                  "raw_sha256": sha256(raw), "made": time.strftime("%Y-%m-%d %H:%M:%S")}
        if mpath:
            config.update({"mistakes_file": str(mpath), "mistakes_sha256": msha})
        cfgs = json.load(open(cfg_path)) if cfg_path.exists() else {}
        cfgs[stem] = config
        json.dump(cfgs, open(cfg_path, "w"), indent=2)
        try:
            conds = parse(raw, steps)
        except Exception as e:  # reported as a failure, never fixed by hand
            print(f"PARSE FAILURE for {stem}: {e} (raw text kept in {run}/{stem}_raw.txt)", flush=True)
            failures += 1
            continue
        dest = run / f"{stem}_conditions.yaml"
        with open(dest, "w") as fh:
            fh.write(f"# Essential conditions for CaptainCook4D '{dish}', generated by scripts/generate_subgoals.py\n"
                     f"# from the task graph only. Never edited by hand. See docs/subgoal_prediction_plan.md.\n")
            yaml.safe_dump({"recipe": recipe, "goal": config["goal"], "status": "generated",
                            "generator": f"{args.model}@{args.revision}", "prompt_file": pf,
                            "prompt_template_sha256": config["prompt_template_sha256"],
                            "raw_sha256": config["raw_sha256"], "git_commit": config["git_commit"],
                            "conditions": conds}, fh, sort_keys=False, allow_unicode=True, width=120)
        print(f"{stem}: {len(conds)} conditions -> {dest}", flush=True)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
