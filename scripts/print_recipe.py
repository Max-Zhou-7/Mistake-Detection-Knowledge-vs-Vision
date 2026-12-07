"""Print a recipe's steps as markdown, from its task graph only (step texts and edges), for reading the
generated condition lists. Same step numbers and order as the generator's prompt (scripts/generate_subgoals.py:
load_graph + topo_order), so a condition's `when` number can be looked up here. Reads no error or step-annotation
file (load_graph refuses those paths).

  python scripts/print_recipe.py microwaveeggsandwich:Microwave_Egg_Sandwich sautedmushrooms:Sauted_Mushrooms
"""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("gen", Path(__file__).with_name("generate_subgoals.py"))
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def main(arg):
    recipe, dish = arg.split(":", 1)
    dish = dish.replace("_", " ")
    steps, edges = gen.load_graph(recipe)
    order = gen.topo_order(steps, edges)
    dest = Path("docs/recipes") / f"{recipe}.md"
    dest.parent.mkdir(exist_ok=True)
    lines = [f"# {dish}: recipe steps", "",
             f"From the task graph only (`{gen.GRAPHS}/{recipe}.json`: step texts and order edges), printed by",
             "`scripts/print_recipe.py`. No error or step-annotation file was read.", "",
             "Numbers are the task graph's step ids, the same numbers the generated conditions use in `when`.",
             "Listed in one order the graph allows (smallest ready step first, as in the generator's prompt);",
             "other orders that respect the constraints below are also valid.", "",
             "## Steps", ""]
    lines += [f"- **{s}**: {steps[s]}" for s in order]
    lines += ["", "## Order constraints (a -> b: a before b)", ""]
    lines += [f"- {a} -> {b}" for a, b in sorted(edges)]
    dest.write_text("\n".join(lines) + "\n")
    print(f"{dest}: {len(steps)} steps, {len(edges)} edges")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        main(a)
