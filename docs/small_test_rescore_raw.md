# Small test rescore (two folds, all 32 recordings)

Ranges: uncertain counted as met / as not met. Necessity over every fine dish (dish_ok=yes); coverage counts
a failed dish only if a broken condition explains its recorded failure (labels/small_test_explains.csv).

## microwaveeggsandwich

| Method | Necessity (fine dishes) | of which normal | Explained coverage | Length (fold 1 / fold 2) |
|---|---|---|---|---|
| A | 12-1 / 15 | 4-0 / 5 | 2 / 3 | 6 / 6 |
| B | 12-4 / 15 | 5-2 / 5 | 2 / 3 | 7 / 8 |

Conditions failing on fine dishes (not met; u = uncertain only):

| Method | Condition | Not met on | Uncertain on |
|---|---|---|---|
| A | salsa_present | 1_33 | 1_7, 1_10, 1_14, 1_19, 1_20, 1_25, 1_34, 1_36, 1_37, 1_43, 1_49 |
| A | cheese_melted | 1_25 | 1_7, 1_19, 1_20, 1_32, 1_33, 1_34, 1_36, 1_42, 1_49 |
| A | egg_over_lettuce | 1_36 | 1_32, 1_34 |
| A | egg_cooked | - | 1_34, 1_37 |
| A | muffin_assembled | - | 1_34 |
| B | ramekin_coated | 1_30, 1_34 | 1_36 |
| B | egg_position | 1_36 | 1_34 |
| B | cheese_melted | - | 1_19, 1_20, 1_25, 1_32, 1_33, 1_34, 1_36, 1_42, 1_49 |
| B | egg_cooked | - | 1_34, 1_37 |
| B | egg_over_lettuce | - | 1_32 |
| B | salsa_present | - | 1_34 |
| B | sandwich_closed | - | 1_34 |

Failed dishes: broken conditions, * = explains the recorded failure:

| Recording | Failure reason | A breaks | B breaks |
|---|---|---|---|
| 1_28 | egg is a wide flat disk overhanging the muffin all round (normal eggs are about muffin size), on a plate | cheese_melted (u) | cheese_melted (u) |
| 1_136 | no sandwich: the egg ends spattered over the microwave floor beside an empty cup; the egg is never put on the muffin | egg_over_lettuce*, muffin_assembled*, cheese_melted (u), salsa_present (u) | sandwich_closed*, egg_position*, cheese_melted (u) |
| 1_143 | sandwich left open: egg and lettuce on the bottom half, top never put on; egg cooked in a large bowl with salsa | cheese_melted, salsa_present, muffin_assembled* | muffin_closed*, sandwich_intact*, cheese_melted |

## sautedmushrooms

| Method | Necessity (fine dishes) | of which normal | Explained coverage | Length (fold 1 / fold 2) |
|---|---|---|---|---|
| A | 7-0 / 10 | 6-0 / 6 | 2 / 2 | 12 / 12 |
| B | 7-0 / 10 | 6-0 / 6 | 0-2 / 2 | 10 / 11 |

Conditions failing on fine dishes (not met; u = uncertain only):

| Method | Condition | Not met on | Uncertain on |
|---|---|---|---|
| A | garlic_added_before_seasoning | 20_29, 20_44, 20_48 | - |
| A | vinegar_added_after_cooking | 20_29, 20_44, 20_48 | - |
| A | all_ingredients_present | 20_29 | 20_25 |
| A | mushrooms_prepared_correctly | 20_44 | 20_48 |
| A | shallot_and_garlic_prepared | 20_48 | - |
| A | oil_heated | - | 20_9, 20_14, 20_16, 20_17, 20_19, 20_22, 20_25, 20_29, 20_44, 20_48 |
| B | mushrooms_sliced | 20_44, 20_48 | - |
| B | shallot_cooked | 20_29 | 20_9, 20_14, 20_16, 20_17, 20_19, 20_22, 20_25, 20_44, 20_48 |
| B | dish_seasoned | - | 20_9, 20_14, 20_16, 20_17, 20_19, 20_22, 20_25, 20_29, 20_44, 20_48 |
| B | garlic_cooked | - | 20_9, 20_14, 20_16, 20_17, 20_19, 20_22, 20_25, 20_29, 20_44, 20_48 |
| B | vinegar_incorporated | - | 20_16, 20_19, 20_25, 20_29 |

Failed dishes: broken conditions, * = explains the recorded failure:

| Recording | Failure reason | A breaks | B breaks |
|---|---|---|---|
| 20_26 | pale, unbrowned mushroom pieces mixed with many green pieces; normal dishes are browned mushrooms with no green | all_ingredients_present, shallot_and_garlic_prepared, mushrooms_cooked_safe*, vinegar_added_after_cooking, garlic_added_before_seasoning, oil_heated (u) | shallot_cooked, vinegar_incorporated, garlic_cooked (u), mushrooms_cooked* (u), dish_seasoned (u) |
| 20_32 | pale grey-pink mushroom pieces, not browned; every normal dish is browned | all_ingredients_present, dish_seasoned, mushrooms_cooked_safe*, oil_heated (u) | dish_seasoned, garlic_cooked (u), mushrooms_cooked* (u), shallot_cooked (u), vinegar_incorporated (u) |

## pooled

| Method | Necessity (fine dishes) | of which normal | Explained coverage | Length (fold 1 / fold 2) |
|---|---|---|---|---|
| A | 19-1 / 25 | 10-0 / 11 | 4 / 5 | 18 / 18 |
| B | 19-4 / 25 | 11-2 / 11 | 2-4 / 5 | 17 / 19 |

