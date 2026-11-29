# Surrogate model of the airstrip screen

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

## Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.80 and is off by 4.5 sites on average, against 0.60 for a straight-line model. The miss is similar across sizes: 4.7 sites when the real count is 0-5, 5.7 when it's 16+ (71 such runs to learn from).
- **Min separation between sites (m) matters most, closely followed by Max slope per 30 m square (%):** scrambling it drops R² by 1.83, versus 1.79 for the next setting. Across its range the average predicted site count goes from 48.6 to 11.3.
- **The real-screen check caught a bias:** the surrogate under-predicts at every length (by 5.4 sites on average): from 1,500 to 2,500 m it predicts 26.0 -> 24.4 sites, while the real screen finds 33 -> 26.

## The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 99 (median 15).

## Which model predicts best (5-fold cross-validation, on runs each model never saw)

| Model | R² (1 = perfect, 0 = no better than the average) | Average error (sites) |
|---|---|---|
| Baseline (always predicts the average) | -0.05 (± 0.04) | 11.7 |
| Linear regression | 0.60 (± 0.20) | 6.5 |
| Random forest | 0.80 (± 0.04) | 4.5 |

The random forest's miss, split by how many sites the real screen found:

| Real site count | Runs | Average miss (sites) |
|---|---|---|
| 0-5 | 17 | 4.7 |
| 6-15 | 62 | 3.0 |
| 16+ | 71 | 5.7 |

Most runs find few sites, so the model has seen few examples of large counts and is least accurate there. More runs in that region would help.

## Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Min separation between sites (m) | 1.83 (± 0.57) |
| 2 | Max slope per 30 m square (%) | 1.79 (± 0.49) |
| 3 | Max distance to a turbine (m) | 0.09 (± 0.02) |
| 4 | Min clearance from a turbine (m) | 0.03 (± 0.02) |
| 5 | Strip length (m) | 0.03 (± 0.02) |

## How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 6.3 at 0.8 | 21.7 at 1.4 | 30.6 at 2 |
| Min separation between sites (m) | 48.6 at 2000 | 17.4 at 6000 | 11.3 at 10000 |
| Max distance to a turbine (m) | 17.0 at 3000 | 21.0 at 11500 | 23.1 at 20000 |
| Min clearance from a turbine (m) | 23.8 at 500 | 19.8 at 1750 | 19.0 at 3000 |
| Strip length (m) | 22.0 at 1500 | 20.2 at 2000 | 19.3 at 2500 |

![Surrogate trends](surrogate_trends.png)

## Trade study: what if the strip had to be longer? (REQ-001)

Every other setting at the screen's default. The surrogate predicts; the real screen checks.

| Strip length (m) | Surrogate predicts | Real screen finds | Off by |
|---|---|---|---|
| 1,500 | 26.0 | 33 | -7.0 |
| 1,700 | 25.2 | 33 | -7.8 |
| 1,830 | 25.2 | 34 | -8.8 |
| 2,000 | 24.8 | 31 | -6.2 |
| 2,200 | 24.7 | 28 | -3.3 |
| 2,400 | 24.3 | 27 | -2.7 |
| 2,500 | 24.4 | 26 | -1.6 |

The surrogate under-predicts at every length (by 5.4 sites on average): from 1,500 to 2,500 m it predicts 26.0 -> 24.4 sites, while the real screen finds 33 -> 26.
Good on average is not the same as good at one particular point. A likely reason here: the default slope limit sits where the site count changes fastest with slope, and 150 runs spread over 5 settings leave few runs near this exact combination, so nearby runs with more sites pull the prediction around. The usual fix is to add real runs concentrated around the point you care about (adaptive sampling), and this check is how you find out that you need to.

## Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.
