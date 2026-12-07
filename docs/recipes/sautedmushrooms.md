# Sauted Mushrooms: recipe steps

From the task graph only (`external/captaincook4d_annotations/task_graphs/sautedmushrooms.json`: step texts and order edges), printed by
`scripts/print_recipe.py`. No error or step-annotation file was read.

Numbers are the task graph's step ids, the same numbers the generated conditions use in `when`.
Listed in one order the graph allows (smallest ready step first, as in the generator's prompt);
other orders that respect the constraints below are also valid.

## Steps

- **2**: Rinse 3 mushrooms under cold water
- **1**: pat rinsed mushrooms dry with a paper towel
- **8**: Chop 1 shallot
- **10**: Pull out mushroom stems
- **6**: Slice the mushrooms
- **14**: Peel 2 garlic cloves
- **7**: mince garlic cloves
- **11**: Heat 1 tbsp olive oil in a large skillet over medium-high heat
- **4**: Once the pan is hot, add the mushrooms
- **9**: cook for 3-5 minutes, stirring often, until mushrooms start to soften and brown
- **5**: Add chopped shallot to the pan
- **3**: cook the pan, often stirring, for 1 minute
- **15**: 1/4 tbsp balsamic vinegar to the pan
- **16**: Add 2 cloves of minced garlic to the pan
- **13**: cook the pan, often stirring, for 1 minute
- **17**: pepper on pan to taste
- **18**: Season pan with salt
- **12**: Transfer the contents of the pan to a serving dish

## Order constraints (a -> b: a before b)

- 1 -> 10
- 2 -> 1
- 3 -> 15
- 3 -> 16
- 4 -> 9
- 5 -> 3
- 6 -> 11
- 7 -> 11
- 8 -> 11
- 9 -> 5
- 10 -> 6
- 11 -> 4
- 13 -> 17
- 13 -> 18
- 14 -> 7
- 15 -> 13
- 16 -> 13
- 17 -> 12
- 18 -> 12
