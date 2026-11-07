# WindRunner airstrip screen: project report

_Built 2026-11-06 18:46 by `build_report.py` from the latest output of each step. The requirements and system model are illustrative, written for this demo; they are not Radia data._

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital thread connecting requirements and a system model to the screen; and a machine-learning surrogate model trained on the screen's own runs.

## At a glance

| Step | What it does | Latest result |
|---|---|---|
| 1. GIS screen | finds flat, open runway sites near the turbines | 4 sites; mean slope 0.501 to 0.707%; 17 spots rejected for a blocked approach |
| 2. Site report (LLM) | the LLM writes an engineer-facing report; the code checks its numbers | written by the LLM; number check passed |
| 3. Agent tuner (LLM) | the LLM proposes settings; the code runs each trial | 7 trials; picked trial 5 (6 sites); the pick meets every modeled requirement |
| 4. Digital thread | requirements -> model -> screen -> verification -> tests -> traceability | 6 of 10 requirements OK; needs attention: REQ-003 (INCONSISTENT), REQ-008 (NEEDS REWRITE; GAP: not in model), REQ-009 (NEEDS REWRITE; GAP: not in model), REQ-010 (GAP: not in model); 9 LLM-drafted tests accepted |
| 5. Surrogate model (ML) | a fast ML estimate of the screen, trained on its real runs | trained on 150 real runs; R² 0.83, off by 1.5 sites on average; Max slope per 30 m square (%) matters most |

**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the harness checks the LLM's work; an engineer approves anything that changes a requirement.

## 1. GIS screen: candidate sites

_From `run_settings.json` (2026-11-05 10:29), `windrunner_candidates.csv` (2026-11-05 10:29), `windrunner_candidates.png` (2026-11-05 10:29)._

**Settings used:**

| Setting | Value |
|---|---|
| max_slope_pct | 1.5 |
| min_separation_m | 5000 |
| max_dist_to_turbine_m | 10000 |
| min_turbine_clearance_m | 1000 |
| top_n | 15 |
| strip_length_m | 1830 |

30.17% of the area is flat and open enough; a runway fits around 4,030 possible center points; 17 spots were rejected because a turbine blocked the approach.

**Candidate sites** (ranked by flatness):

| Rank | Runway | Heading | Mean slope % | End-to-end grade % | Elevation m | Nearest turbine m | Blocking turbines | Lat, lon |
|---|---|---|---|---|---|---|---|---|
| 1 | 10/28 | 105° | 0.501 | 0.19 | 1,649.4 | 2,970 | 0 | 39.26399, -103.36603 |
| 2 | 15/33 | 150° | 0.625 | 0.404 | 1,656.5 | 6,821 | 0 | 39.11738, -103.65362 |
| 3 | 10/28 | 105° | 0.678 | 0.606 | 1,664.7 | 2,881 | 0 | 39.26495, -103.43555 |
| 4 | 14/32 | 135° | 0.707 | 0.33 | 1,683.2 | 4,392 | 0 | 39.17877, -103.67954 |

![Candidate sites](windrunner_candidates.png)

_Cyan: candidate runways, numbered by flatness. Black dots: turbines. Light orange: anywhere a strip fits._

## 2. Site report (written by the LLM)

_From `site_report.md` (2026-11-05 10:32)._

> Written by the LLM from the table above. The number check at the end confirms every number exists in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the comparisons critically.

#### Summary
Four candidate sites were evaluated for a 1,830 m semi-prepared airstrip, ranked by mean slope with Site 1 (0.501%) flattest and Site 4 (0.707%) steepest. All four sites have zero Part 77 approach surface penetrations, and nearest turbine distances range from 2,881 m (Site 3) to 6,821 m (Site 2), exceeding the 1,000 m minimum turbine clearance. End-to-end grades vary from 0.19% (Site 1) to 0.606% (Site 3), and the screen's minimum turbine separation threshold of 5,000 m is met only by Site 2 (6,821 m), while Sites 1, 3, and 4 have closer turbines. All sites have mean slopes below the 1.5% maximum, but elevation ranges from 1,649.4 m (Site 1) to 1,683.2 m (Site 4).

#### Site-by-site notes
**Site 1 (rank 1):** approx_runway 10/28, true_heading_deg 105.0, mean_slope_pct 0.501, end_to_end_grade_pct 0.19, elevation_m 1,649.4, nearest_turbine_m 2,970, part77_penetrations 0.  
**Site 2 (rank 2):** approx_runway 15/33, true_heading_deg 150.0, mean_slope_pct 0.625, end_to_end_grade_pct 0.404, elevation_m 1,656.5, nearest_turbine_m 6,821, part77_penetrations 0.  
**Site 3 (rank 3):** approx_runway 10/28, true_heading_deg 105.0, mean_slope_pct 0.678, end_to_end_grade_pct 0.606, elevation_m 1,664.7, nearest_turbine_m 2,881, part77_penetrations 0.  
**Site 4 (rank 4):** approx_runway 14/32, true_heading_deg 135.0, mean_slope_pct 0.707, end_to_end_grade_pct 0.33, elevation_m 1,683.2, nearest_turbine_m 4,392, part77_penetrations 0.

#### Trade-offs between the top sites
Comparing the top-ranked sites: Site 1 has the lowest mean slope at 0.501% and the shallowest end-to-end grade at 0.19%, while Site 2 has a higher mean slope (0.625%) and steeper grade (0.404%), both still well below the 1.5% maximum. Site 2's nearest turbine is 6,821 m, the greatest distance among the four sites, providing the strongest turbine clearance, whereas Site 1's turbine is 2,970 m away. Site 1 sits at 1,649.4 m elevation, lower than Site 2's 1,656.5 m, which may affect aircraft performance but is within the dataset range. Site 3, though third-ranked, has the second-closest turbine at 2,881 m and the steepest end-to-end grade of 0.606% among the top three, while its mean slope of 0.678% is higher than Sites 1 and 2. All sites share zero Part 77 penetrations and runway headings of 105.0°, 150.0°, 105.0°, and 135.0° for ranks 1 through 4 respectively.

#### What this screen cannot tell us
This screening cannot evaluate critical engineering factors such as soil bearing strength, drainage, or flood risk, as those data layers were not included. Elevation values derive from the 30 m Copernicus GLO-30 model, which includes buildings and trees and is too coarse for precise engineering design. Land cover data (ESA WorldCover 2021) may miss narrow roads or surface features. The Part 77 approach surface dimensions are approximate, not exact FAA values. Runway orientation was selected based on flatness, not prevailing wind conditions. No earthwork (cut-and-fill) estimates are provided; sites are screened as-is. Aircraft performance at the site elevations (1,649–1,683 m) and expected temperatures is not modeled. Additionally, land ownership, power lines, and airspace data are absent, meaning the ranked sites require validation with detailed surveys and complementary data before final selection.

#### Recommended next checks
1. Conduct ground-truthing surveys to assess soil bearing strength, drainage, and frost depth at the top-ranked sites, as these factors were not captured in the current screen.  
2. Obtain high-resolution elevation data (e.g., LiDAR) to refine the 1,830 m strip profile and verify cut-and-fill requirements, given the coarse 30 m GLO-30 elevation model.  
3. Review exact FAA Part 77 approach surface dimensions and ensure turbine clearance meets certified design criteria beyond the simplified screen values.  
4. Check for nearby obstacles, power lines, and land ownership or usage restrictions not represented in the existing dataset.  
5. Model aircraft performance at the site elevations (1,649–1,683 m) and anticipated temperature conditions for the very large cargo aircraft, as performance was not assessed in this screen.

---
#### Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).

## 3. Agent tuner (the LLM tunes the settings)

_From `agent_summary.md` (2026-11-06 18:46), `agent_trace.json` (2026-11-06 18:46), `agent_best_sites.png` (2026-11-06 18:46)._

> The LLM chose each trial's settings, within ranges taken from the requirements; the code ran every trial and computed every number, and the digital thread checked the pick against the requirements. The full log is in `agent_trace.json`.

**Goal:** Find at least 6 distinct candidate sites. Every site should have an average slope under 1.0% and an end-to-end grade under 1.0%. Prefer sites closer to the turbines. Never accept a slope limit above 2.0%.

**Model:** nvidia/nemotron-3.5-lightning-30b-a3b

**Allowed ranges** (narrowed by the requirements in `windrunner_ground_ops.sysml`):

| Setting | Allowed range | Set by |
|---|---|---|
| max_slope_pct | 0.8 to 1.5 | REQ-002 (strip.maxPointGradePct <= 1.5) |
| min_separation_m | 2000 to 10000 | no requirement; screen limit |
| max_dist_to_turbine_m | 3000 to 10000 | REQ-006 (site.distanceToNearestTurbineM <= 10000) |
| min_turbine_clearance_m | 1000 to 3000 | REQ-005 (site.distanceToNearestTurbineM >= 1000) |

| Trial | Slope limit % | Separation m | Max dist m | Clearance m | Sites | Worst slope % | Agent's reasoning |
|---|---|---|---|---|---|---|---|
| 0 | 1.5 | 5000 | 10000 | 1000 | 4 | 0.707 | baseline: default settings |
| 1 | 1.5 | 3000 | 10000 | 1000 | 6 | 0.707 | Reducing min_separation_m from 5000 to 3000 should allow more distinct candidate sites to be reported within the existing search area, helping reach the target of at least 6 sites while slope and turbine-distance constraints remain unchanged and already compliant. |
| 2 | 1.5 | 3000 | 7000 | 1000 | 5 | 0.707 | Lowering max_dist_to_turbine_m from 10000 to 7000 tests whether at least 6 valid sites can still be found while preferentially selecting locations closer to turbines, balancing site count with the goal of turbine proximity. |
| 3 | 1.5 | 2000 | 7000 | 1000 | 5 | 0.707 | Lowering min_separation_m from 3000 to 2000 while keeping max_dist_to_turbine_m at 7000 tests whether increased site density can achieve the >=6 site target at closer turbine distances than Trial 1's 4446.5m median. |
| 4 | 1.5 | 2000 | 8000 | 1000 | 5 | 0.707 | Testing if max_dist_to_turbine_m=8000 with min_separation_m=2000 yields >=6 sites while keeping median turbine distance below Trial 1's 4446.5m, optimizing the proximity-site count trade-off. |
| 5 | 1.5 | 2000 | 10000 | 1000 | 6 | 0.707 | Testing if min_separation_m=2000 combined with max_dist_to_turbine_m=10000 achieves >=6 sites while maintaining a lower median turbine distance than Trial 1, balancing site count and turbine proximity. |
| 6 | 1.5 | 2000 | 9000 | 1000 | 5 | 0.707 | Testing if max_dist_to_turbine_m=9000 with min_separation_m=2000 still yields >=6 sites while achieving a closer median turbine distance than Trial 5's 4172m, narrowing the proximity-site count trade-off. |

**Agent's pick:** trial 5. Trial 5 achieved the required 6 distinct candidate sites while keeping all mean slope and end-to-end grade values under 1.0% (best mean slope 0.501%, worst end-to-end grade 0.606%). It also achieved a closer median turbine distance of 4172.0 m compared to Trial 1's 4446.5 m, better satisfying the preference for turbine proximity without reducing site count.

**Requirements check of the pick** (by the digital thread, against `windrunner_ground_ops.sysml`): no modeled requirement fails.

| Requirement | Rule | Result | Detail |
|---|---|---|---|
| REQ-001 | `strip.lengthM >= 1830` | PASS | 6/6 sites meet strip.lengthM >= 1830 |
| REQ-002 | `strip.maxPointGradePct <= 1.5` | PASS (by design) | the run's max_slope_pct was 1.5, within strip.maxPointGradePct <= 1.5 |
| REQ-003 | `strip.endToEndGradePct <= 1.2` | PASS | 6/6 sites meet strip.endToEndGradePct <= 1.2 |
| REQ-004 | `approach.turbinePenetrations == 0` | PASS | 6/6 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 6/6 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 6/6 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |

![Sites from the agent's pick](agent_best_sites.png)

## 4. Digital thread: requirements to verification

_From `thread_report.md` (2026-11-05 10:41), `traceability.csv` (2026-11-05 10:41), `test_cases.json` (2026-11-05 10:41)._

> Most PASS results confirm the model's numbers really reached the screen, since the screen already filters by them. REQ-003 (end-to-end grade) is the one independent check: it's measured after the screen runs.

_Illustrative requirements and model written for this demo; not Radia data._

#### Summary

10 requirements: 6 OK, 4 need attention (section 7). The screen, run with settings taken from the model, found 4 site(s).

#### 1. Requirements quality

| Req | Problems found |
|---|---|
| REQ-001 | none |
| REQ-002 | none |
| REQ-003 | none |
| REQ-004 | none |
| REQ-005 | none |
| REQ-006 | none |
| REQ-007 | none |
| REQ-008 | no 'shall', so it reads as a wish rather than an obligation; weak word(s): should; vague term(s) that can't be measured: adequate, reasonably, close to; looks like two requirements joined by 'and'; no number or measurable criterion, so it can't be verified |
| REQ-009 | vague term(s) that can't be measured: suitable; no number or measurable criterion, so it can't be verified |
| REQ-010 | none |

**Suggested rewrites (LLM; an engineer must approve before changing the requirement):**

- **REQ-008**: The airstrip shall be located within [TBD: maximum allowable distance] of existing roads and shall have drainage capacity meeting [TBD: specified standards]. _(Original requirement combined two vague criteria ('reasonably close' and 'adequate drainage'). Rewritten with 'shall' and [TBD] placeholders to make it measurable. Consider separating into two distinct requirements after [TBD] values are decided.)_
- **REQ-009**: The airstrip surface shall have [TBD: minimum load-bearing capacity] and [TBD: surface condition specifications] to support WindRunner operations. _(Original used vague term 'suitable'. Rewritten with 'shall' and [TBD] placeholders for required measurable criteria. Specific values to be decided based on WindRunner specifications.)_

#### 2. Model validation (model vs. requirement text vs. code)

- **REQ-003**: model says strip.endToEndGradePct <= 1.2, but the requirement text says: "The elevation difference between the two ends of the airstrip shall not exceed 1.0% of its length."

#### 3. Screen settings derived from the model

| Setting | Value | Set by |
|---|---|---|
| strip_length_m | 1830 | REQ-001 |
| max_slope_pct | 1.5 | REQ-002 |
| min_turbine_clearance_m | 1000 | REQ-005 |
| max_dist_to_turbine_m | 10000 | REQ-006 |

#### 4. Verification against the screen's results

| Req | Result | Detail |
|---|---|---|
| REQ-001 | PASS | 4/4 sites meet strip.lengthM >= 1830 |
| REQ-002 | PASS (by design) | enforced by screen setting derived from REQ-002; every reported site satisfies it |
| REQ-003 | PASS | 4/4 sites meet strip.endToEndGradePct <= 1.2; under the text's 1.0 instead, 4/4 would pass |
| REQ-004 | PASS | 4/4 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | PASS | 4/4 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | PASS | 4/4 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |

#### 5. Test cases

16 accepted test case(s), saved in test_cases.json.

Rejected 1 LLM-drafted test(s):
- LLM-REQ-010-01 (REQ-010): pass criteria leave out the requirement's threshold

#### 6. Traceability matrix

| Req | Name | Model element | Satisfied by | Drives setting | Verification | Tests | Status |
|---|---|---|---|---|---|---|---|
| REQ-001 | Minimum strip length | MinStripLength | candidateSite.strip | strip_length_m | PASS | 2 | **OK** |
| REQ-002 | Maximum local grade | MaxLocalGrade | candidateSite.strip | max_slope_pct | PASS (by design) | 2 | **OK** |
| REQ-003 | Maximum end-to-end grade | MaxEndToEndGrade | candidateSite.strip | - | PASS | 2 | **INCONSISTENT** |
| REQ-004 | Clear approach | ClearApproach | candidateSite.approach | - | PASS | 2 | **OK** |
| REQ-005 | Turbine clearance | TurbineClearance | candidateSite | min_turbine_clearance_m | PASS | 2 | **OK** |
| REQ-006 | Proximity to wind farm | WindFarmProximity | candidateSite | max_dist_to_turbine_m | PASS | 2 | **OK** |
| REQ-007 | Land cover | SuitableLandCover | candidateSite | - | PASS (by design) | 2 | **OK** |
| REQ-008 | Access and drainage | - | - | - | NOT VERIFIED | 1 | **NEEDS REWRITE; GAP: not in model** |
| REQ-009 | Surface | - | - | - | NOT VERIFIED | 1 | **NEEDS REWRITE; GAP: not in model** |
| REQ-010 | Wind alignment | - | - | - | NOT VERIFIED | 0 | **GAP: not in model** |

#### 7. What needs attention

- **REQ-003 (Maximum end-to-end grade)**: the model and the requirement text disagree; decide which is right, then fix the other.
- **REQ-008 (Access and drainage)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-009 (Surface)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-010 (Wind alignment)**: add it to the system model with a constraint the screen or a test can check.

## 5. Surrogate model (machine learning on the screen's runs)

_From `surrogate_report.md` (2026-11-05 10:42), `surrogate_runs.csv` (2026-11-05 09:26), `surrogate_trends.png` (2026-11-05 10:42)._

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

#### Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.83 and is off by 1.5 sites on average, against 0.64 for a straight-line model. But the miss grows with the answer: 0.6 sites when the real count is 0-5, 6.6 when it's 16+ (only 12 such runs to learn from).
- **Max slope per 30 m square (%) matters most by far:** scrambling it drops R² by 2.14, versus 0.13 for the next setting. Across its range the average predicted site count goes from 0.1 to 18.7.
- **The real-screen check caught a bias:** the surrogate over-predicts at every length (by 2.4 sites on average): from 1,500 to 2,500 m it predicts 8.4 -> 4.5 sites, while the real screen finds 8 -> 1.

#### The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 34 (median 1.5).

#### Which model predicts best (5-fold cross-validation, on runs each model never saw)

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

#### Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Max slope per 30 m square (%) | 2.14 (± 0.43) |
| 2 | Min separation between sites (m) | 0.13 (± 0.08) |
| 3 | Strip length (m) | 0.06 (± 0.03) |
| 4 | Max distance to a turbine (m) | 0.05 (± 0.02) |
| 5 | Min clearance from a turbine (m) | 0.01 (± 0.01) |

#### How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 0.1 at 0.8 | 1.4 at 1.4 | 18.7 at 2 |
| Min separation between sites (m) | 6.3 at 2000 | 4.6 at 6000 | 3.8 at 10000 |
| Max distance to a turbine (m) | 4.3 at 3000 | 4.7 at 11500 | 4.9 at 20000 |
| Min clearance from a turbine (m) | 5.4 at 500 | 4.4 at 1750 | 4.7 at 3000 |
| Strip length (m) | 6.1 at 1500 | 4.5 at 2000 | 3.7 at 2500 |

![Surrogate trends](surrogate_trends.png)

#### Trade study: what if the strip had to be longer? (REQ-001)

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

#### Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.

## Caveats across the project

- **A screening tool, not engineering.** 30 m elevation data, a simplified approach surface, and no soil,
  drainage, ownership or wind data. Every site needs a proper survey.
- **LLM text is checked for invented numbers, not for reasoning.** The site report and the agent's
  explanations can still compare things wrongly; an engineer reviews them.
- **The agent is only as good as its goal and feedback.** It can't choose settings outside what the
  requirements allow, but it can spend rounds on small, unhelpful changes.
- **The digital thread uses stand-ins.** `requirements.json` stands in for Jama and the `.sysml` file for a
  SysML tool such as Genesys; there's no CAD or PLM link yet.
- **The surrogate model estimates.** It's least accurate where it saw few examples (large site counts and
  the default operating point), so decisions use real runs.
