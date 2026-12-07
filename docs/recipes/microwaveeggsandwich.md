# Microwave Egg Sandwich: recipe steps

From the task graph only (`external/captaincook4d_annotations/task_graphs/microwaveeggsandwich.json`: step texts and order edges), printed by
`scripts/print_recipe.py`. No error or step-annotation file was read.

Numbers are the task graph's step ids, the same numbers the generated conditions use in `when`.
Listed in one order the graph allows (smallest ready step first, as in the generator's prompt);
other orders that respect the constraints below are also valid.

## Steps

- **3**: Coat a 6-oz. ramekin cup with cooking spray
- **1**: Pour 1 egg into the ramekin cup
- **4**: Microwave the ramekin cup uncovered on high for 30 seconds
- **11**: stir the ramekin cup
- **8**: Continue to Microwave for 15-30 more seconds or until the egg is almost set
- **6**: Top cup with 1 tablespoon of salsa
- **5**: sprinkle 1 tablespoon of cheese on cup
- **10**: Microwave just until cheese melts, about 10 seconds
- **12**: Cut the English muffin into two pieces with a knife
- **9**: Line the bottom piece of the English muffin with lettuce
- **2**: Place the egg from the cup over the lettuce
- **7**: replace the top of the English muffin

## Order constraints (a -> b: a before b)

- 1 -> 4
- 2 -> 7
- 3 -> 1
- 4 -> 11
- 5 -> 10
- 6 -> 5
- 8 -> 6
- 9 -> 2
- 10 -> 2
- 11 -> 8
- 12 -> 9
