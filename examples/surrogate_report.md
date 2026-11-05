# Surrogate model of the airstrip screen

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

## Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.83 and is off by 1.5 sites on average, against 0.64 for a straight-line model. But the miss grows with the answer: 0.6 sites when the real count is 0-5, 6.6 when it's 16+ (only 12 such runs to learn from).
- **Max slope per 30 m square (%) matters most by far:** scrambling it drops R² by 2.14, versus 0.13 for the next setting. Across its range the average predicted site count goes from 0.1 to 18.7.
- **The real-screen check caught a bias:** the surrogate over-predicts at every length (by 2.4 sites on average): from 1,500 to 2,500 m it predicts 8.4 -> 4.5 sites, while the real screen finds 8 -> 1.

## The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 34 (median 1.5).

## Which model predicts best (5-fold cross-validation, on runs each model never saw)

| Model | R² (1 = perfect, 0 = no better than the average) | Average error (sites) |
|---|---|---|
| Baseline (always predicts the average) | -0.02 (± 0.01) | 5.0 |
| Linear regression | 0.64 (± 0.06) | 2.9 |
| Random forest | 0.83 (± 0.04) | 1.5 |

The random forest's miss, split by how many sites the real screen found:

| Real site count | Runs | Average miss (sites) |
|---|---|---|
| 0-5 | 105 | 0.6 |
| 6-15 | 33 | 2.3 |
| 16+ | 12 | 6.6 |

Most runs find few sites, so the model has seen few examples of large counts and is least accurate there. More runs in that region would help.

## Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Max slope per 30 m square (%) | 2.14 (± 0.43) |
| 2 | Min separation between sites (m) | 0.13 (± 0.08) |
| 3 | Strip length (m) | 0.06 (± 0.03) |
| 4 | Max distance to a turbine (m) | 0.05 (± 0.02) |
| 5 | Min clearance from a turbine (m) | 0.01 (± 0.01) |

## How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 0.1 at 0.8 | 1.4 at 1.4 | 18.7 at 2 |
| Min separation between sites (m) | 6.3 at 2000 | 4.6 at 6000 | 3.8 at 10000 |
| Max distance to a turbine (m) | 4.3 at 3000 | 4.7 at 11500 | 4.9 at 20000 |
| Min clearance from a turbine (m) | 5.4 at 500 | 4.4 at 1750 | 4.7 at 3000 |
| Strip length (m) | 6.1 at 1500 | 4.5 at 2000 | 3.7 at 2500 |

![Surrogate trends](surrogate_trends.png)

## Trade study: what if the strip had to be longer? (REQ-001)

Every other setting at the screen's default. The surrogate predicts; the real screen checks.

| Strip length (m) | Surrogate predicts | Real screen finds | Off by |
|---|---|---|---|
| 1,500 | 8.4 | 8 | +0.4 |
| 1,700 | 6.6 | 5 | +1.6 |
| 1,830 | 6.3 | 4 | +2.3 |
| 2,000 | 5.5 | 3 | +2.5 |
| 2,200 | 4.6 | 2 | +2.6 |
| 2,400 | 4.5 | 1 | +3.5 |
| 2,500 | 4.5 | 1 | +3.5 |

The surrogate over-predicts at every length (by 2.4 sites on average): from 1,500 to 2,500 m it predicts 8.4 -> 4.5 sites, while the real screen finds 8 -> 1.
Good on average is not the same as good at one particular point. A likely reason here: the default slope limit sits where the site count changes fastest with slope, and 150 runs spread over 5 settings leave few runs near this exact combination, so nearby runs with more sites pull the prediction around. The usual fix is to add real runs concentrated around the point you care about (adaptive sampling), and this check is how you find out that you need to.

## Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.
