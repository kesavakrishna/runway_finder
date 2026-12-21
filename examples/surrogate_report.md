# Surrogate model of the airstrip screen

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

## Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.78 and is off by 3.7 sites on average, against 0.60 for a straight-line model. The miss is similar across sizes: 3.3 sites when the real count is 0-5, 4.8 when it's 16+ (65 such runs to learn from).
- **Max slope per 30 m square (%) matters most, closely followed by Min separation between sites (m):** scrambling it drops R² by 2.18, versus 1.80 for the next setting. Across its range the average predicted site count goes from 5.4 to 27.4.
- **The real-screen check caught a bias:** its misses go both ways, -6.8 to +0.3 sites.

## The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 80 (median 14).

## Which model predicts best (5-fold cross-validation, on runs each model never saw)

| Model | R² (1 = perfect, 0 = no better than the average) | Average error (sites) |
|---|---|---|
| Baseline (always predicts the average) | -0.06 (± 0.06) | 9.2 |
| Linear regression | 0.60 (± 0.26) | 5.0 |
| Random forest | 0.78 (± 0.06) | 3.7 |

The random forest's miss, split by how many sites the real screen found:

| Real site count | Runs | Average miss (sites) |
|---|---|---|
| 0-5 | 18 | 3.3 |
| 6-15 | 67 | 2.8 |
| 16+ | 65 | 4.8 |

Most runs find few sites, so the model has seen few examples of large counts and is least accurate there. More runs in that region would help.

## Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Max slope per 30 m square (%) | 2.18 (± 0.60) |
| 2 | Min separation between sites (m) | 1.80 (± 0.58) |
| 3 | Max distance to a turbine (m) | 0.12 (± 0.03) |
| 4 | Strip length (m) | 0.07 (± 0.02) |
| 5 | Min clearance from a turbine (m) | 0.04 (± 0.02) |

## How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 5.4 at 0.8 | 17.6 at 1.4 | 27.4 at 2 |
| Min separation between sites (m) | 36.9 at 2000 | 15.6 at 6000 | 10.6 at 10000 |
| Max distance to a turbine (m) | 14.1 at 3000 | 17.7 at 11500 | 19.2 at 20000 |
| Min clearance from a turbine (m) | 19.9 at 500 | 16.5 at 1750 | 15.9 at 3000 |
| Strip length (m) | 19.3 at 1500 | 16.8 at 2000 | 15.5 at 2500 |

![Surrogate trends](surrogate_trends.png)

## Trade study: what if the strip had to be longer? (REQ-001)

Every other setting at the screen's default. The surrogate predicts; the real screen checks.

| Strip length (m) | Surrogate predicts | Real screen finds | Off by |
|---|---|---|---|
| 1,500 | 24.8 | 31 | -6.2 |
| 1,700 | 23.6 | 30 | -6.4 |
| 1,830 | 23.2 | 30 | -6.8 |
| 2,000 | 22.8 | 28 | -5.2 |
| 2,200 | 22.4 | 25 | -2.6 |
| 2,400 | 21.8 | 23 | -1.2 |
| 2,500 | 21.3 | 21 | +0.3 |

Its misses go both ways, -6.8 to +0.3 sites.
Good on average is not the same as good at one particular point. A likely reason here: the default slope limit sits where the site count changes fastest with slope, and 150 runs spread over 5 settings leave few runs near this exact combination, so nearby runs with more sites pull the prediction around. The usual fix is to add real runs concentrated around the point you care about (adaptive sampling), and this check is how you find out that you need to.

## Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.
