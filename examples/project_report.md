# WindRunner airstrip screen: project report

_Built 2026-11-29 10:42 by `build_report.py` from the latest output of each step. The requirements and system model are illustrative, written for this demo; they are not Radia data._

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital thread connecting requirements and a system model to the screen; and a machine-learning surrogate model trained on the screen's own runs.

## At a glance

| Step | What it does | Latest result |
|---|---|---|
| 1. GIS screen | finds flat, open runway sites near the turbines | 15 sites; mean slope 0.401 to 0.619%; 31 spots rejected for a blocked approach; ground check: 11 flat, 4 rough |
| 2. Site report (LLM) | the LLM writes an engineer-facing report; the code checks its numbers | written by the LLM; number check passed; comparison check passed |
| 3. Agent tuner (LLM) | the LLM proposes settings; the code runs each trial | 7 trials; picked trial 5 (6 sites); the pick meets every modeled requirement |
| 4. Digital thread | requirements -> model -> screen -> verification -> tests -> traceability | 7 of 11 requirements OK; needs attention: REQ-003 (INCONSISTENT), REQ-008 (NEEDS REWRITE; GAP: not in model), REQ-009 (NEEDS REWRITE; GAP: not in model), REQ-010 (GAP: not in model); rules only, no LLM |
| 5. Surrogate model (ML) | a fast ML estimate of the screen, trained on its real runs | trained on 150 real runs; R² 0.80, off by 4.5 sites on average; Min separation between sites (m) matters most |
| 6. Validation | the screen against real runways, and its picks against bare-earth heights | real runways accepted: 4/35 before the fix, 22/35 after; picks as flat as a real runway: 4/4 before, 11/15 after |

**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the harness checks the LLM's work; an engineer approves anything that changes a requirement.

## 1. GIS screen: candidate sites

_From `run_settings.json` (2026-11-28 21:54), `windrunner_candidates.csv` (2026-11-28 21:54), `windrunner_candidates.png` (2026-11-28 21:54)._

**Settings used:**

| Setting | Value |
|---|---|
| max_slope_pct | 1.5 |
| min_separation_m | 5000 |
| max_dist_to_turbine_m | 10000 |
| min_turbine_clearance_m | 1000 |
| top_n | 15 |
| strip_length_m | 1830 |
| smooth_squares | 3 |
| allow_rough_pct | 5 |

34.36% of the area is flat and open enough; a runway fits around 167,225 possible center points; 31 spots were rejected because a turbine blocked the approach.

**Candidate sites** (ranked by flatness; the ground check re-measures each one with USGS bare-earth data, see `ground_check.py`):

| Rank | Runway | Heading | Mean slope % | End-to-end grade % | Elevation m | Nearest turbine m | Blocking turbines | Ground check | Lat, lon |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 10/28 | 105° | 0.401 | 0.19 | 1,649.4 | 2,970 | 0 | flat | 39.26399, -103.36603 |
| 2 | 02/20 | 15° | 0.457 | 0.265 | 1,653.2 | 7,093 | 0 | flat | 39.11383, -103.65091 |
| 3 | 18/36 | 0° | 0.474 | 0.024 | 1,731.8 | 9,648 | 0 | **rough** | 39.43660, -103.88209 |
| 4 | 02/20 | 15° | 0.49 | 0.337 | 1,696.4 | 4,924 | 0 | flat | 39.27081, -103.84474 |
| 5 | 08/26 | 75° | 0.491 | 0.257 | 1,686.5 | 4,640 | 0 | flat | 39.08212, -103.71533 |
| 6 | 10/28 | 105° | 0.5 | 0.422 | 1,652.2 | 5,844 | 0 | **rough** | 39.27174, -103.75222 |
| 7 | 15/33 | 150° | 0.5 | 0.382 | 1,649.7 | 9,961 | 0 | flat | 39.06963, -103.63857 |
| 8 | 15/33 | 150° | 0.513 | 0.212 | 1,685.1 | 4,375 | 0 | flat | 39.18150, -103.68261 |
| 9 | 03/21 | 30° | 0.53 | 0.356 | 1,720.1 | 1,922 | 0 | flat | 39.22515, -103.87503 |
| 10 | 06/24 | 60° | 0.542 | 0.41 | 1,584.0 | 1,465 | 0 | **rough** | 39.41445, -103.35869 |
| 11 | 14/32 | 135° | 0.551 | 0.437 | 1,619.5 | 8,880 | 0 | flat | 39.24160, -103.66689 |
| 12 | 15/33 | 150° | 0.578 | 0.452 | 1,769.7 | 7,270 | 0 | flat | 39.06802, -103.84042 |
| 13 | 10/28 | 105° | 0.59 | 0.425 | 1,713.9 | 8,250 | 0 | **rough** | 39.29080, -103.89903 |
| 14 | 08/26 | 75° | 0.607 | 0.454 | 1,621.9 | 1,006 | 0 | flat | 39.31169, -103.35587 |
| 15 | 10/28 | 105° | 0.619 | 0.602 | 1,664.7 | 2,858 | 0 | flat | 39.26522, -103.43555 |

![Candidate sites](windrunner_candidates.png)

_Cyan: candidate runways, numbered by flatness. Black dots: turbines. Light orange: anywhere a strip fits._

## 2. Site report (written by the LLM)

_From `site_report.md` (2026-11-29 10:41)._

> Written by the LLM from the table above. The number check at the end confirms every number exists in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the comparisons critically.

#### Summary
The 15 ranked candidate sites have mean slopes from 0.401% (rank 1) to 0.619% (rank 15), all within the 1.5% maximum slope threshold. The nearest turbine distance ranges from 1006 m (rank 14) to 9961 m (rank 7), and four sites (ranks 3, 6, 10, 13) were flagged as rough by the ground check. Elevation spans from 1584 m (rank 10) to 1769.7 m (rank 12), with end-to-end grades from 0.024% (rank 3) to 0.602% (rank 15). Data limitations include coarse 30 m elevation modeling and the need for finer bare-earth ground re-measurement in engineering design.

#### Site-by-site notes
Rank 1: approx_runway 10/28, true heading 105.0°, mean slope 0.401% (the flattest per the screen's mean slope ranking), end-to-end grade 0.19%, elevation 1649.4 m, nearest turbine 2970 m, part77 penetrations 0, ground p95 slope 1.01%, ground check flat.  
Rank 2: approx_runway 02/20, true heading 15.0°, mean slope 0.457%, end-to-end grade 0.265%, elevation 1653.2 m, nearest turbine 7093 m, part77 penetrations 0, ground p95 slope 1.07%, ground check flat.  
Rank 3: approx_runway 18/36, true heading 0.0°, mean slope 0.474%, end-to-end grade 0.024% (the smallest grade per the screen's end-to-end grade ranking), elevation 1731.8 m, nearest turbine 9648 m, part77 penetrations 0, ground p95 slope 2.27%, ground check rough (flagged as rough per screen).  
Rank 4: approx_runway 02/20, true heading 15.0°, mean slope 0.49%, end-to-end grade 0.337%, elevation 1696.4 m, nearest turbine 4924 m, part77 penetrations 0, ground p95 slope 1.35%, ground check flat.  
Rank 5: approx_runway 08/26, true heading 75.0°, mean slope 0.491%, end-to-end grade 0.257%, elevation 1686.5 m, nearest turbine 4640 m, part77 penetrations 0, ground p95 slope 1.31%, ground check flat.  
Rank 6: approx_runway 10/28, true heading 105.0°, mean slope 0.5%, end-to-end grade 0.422%, elevation 1652.2 m, nearest turbine 5844 m, part77 penetrations 0, ground p95 slope 2.31%, ground check rough (flagged as rough per screen).  
Rank 7: approx_runway 15/33, true heading 150.0°, mean slope 0.5%, end-to-end grade 0.382%, elevation 1649.7 m, nearest turbine 9961 m (the farthest from turbines per the screen's turbine distance ranking), part77 penetrations 0, ground p95 slope 1.17%, ground check flat.  
Rank 8: approx_runway 15/33, true heading 150.0°, mean slope 0.513%, end-to-end grade 0.212%, elevation 1685.1 m, nearest turbine 4375 m, part77 penetrations 0, ground p95 slope 1.32%, ground check flat.  
Rank 9: approx_runway 03/21, true heading 30.0°, mean slope 0.53%, end-to-end grade 0.356%, elevation 1720.1 m, nearest turbine 1922 m, part77 penetrations 0, ground p95 slope 0.98% (the smoothest per the screen's ground p95 ranking), ground check flat.  
Rank 10: approx_runway 06/24, true heading 60.0°, mean slope 0.542%, end-to-end grade 0.41%, elevation 1584.0 m (the lowest per the screen's elevation ranking), nearest turbine 1465 m (2nd closest per the screen's turbine distance ranking), part77 penetrations 0, ground p95 slope 3.84% (the roughest per the screen's ground p95 ranking), ground check rough (flagged as rough per screen).  
Rank 11: approx_runway 14/32, true heading 135.0°, mean slope 0.551%, end-to-end grade 0.437%, elevation 1619.5 m, nearest turbine 8880 m, part77 penetrations 0, ground p95 slope 1.06%, ground check flat.  
Rank 12: approx_runway 15/33, true heading 150.0°, mean slope 0.578%, end-to-end grade 0.452%, elevation 1769.7 m (the highest per the screen's elevation ranking), nearest turbine 7270 m, part77 penetrations 0, ground p95 slope 0.98%, ground check flat.  
Rank 13: approx_runway 10/28, true heading 105.0°, mean slope 0.59%, end-to-end grade 0.425%, elevation 1713.9 m, nearest turbine 8250 m, part77 penetrations 0, ground p95 slope 3.63%, ground check rough (flagged as rough per screen).  
Rank 14: approx_runway 08/26, true heading 75.0°, mean slope 0.607%, end-to-end grade 0.454%, elevation 1621.9 m, nearest turbine 1006 m (the closest per the screen's turbine distance ranking), part77 penetrations 0, ground p95 slope 1.11%, ground check flat.  
Rank 15: approx_runway 10/28, true heading 105.0°, mean slope 0.619% (the steepest per the screen's mean slope ranking), end-to-end grade 0.602% (the largest grade per the screen's end-to-end grade ranking), elevation 1664.7 m, nearest turbine 2858 m, part77 penetrations 0, ground p95 slope 1.04%, ground check flat. (Note: elevation model smoothing and other screen limitations apply as per the known constraints.)

#### Trade-offs between the top sites

Rank 1 provides the flattest mean slope at 0.401% but has a moderate end-to-end grade of 0.19% and elevation of 1,649.4 m with the nearest turbine 2,970 m away; rank 3 achieves the smallest end-to-end grade at 0.024% yet its mean slope of 0.474% is steeper and the ground check flags it as rough, while its nearest turbine stands at 9,648 m. The computed facts confirm that mean slope increases monotonically from rank 1 (0.401%) through 15 (0.619%), end-to-end grades range from 0.024% at rank 3 to 0.602% at rank 15, and turbine distances span from 1,006 m (rank 14) to 9,961 m (rank 7), with rank 1 at 2,970 m; additionally, sites ranked 3, 6, 10, and 13 are flagged as rough in ground check, indicating that even among top-ranked candidates, surface roughness may require closer engineering scrutiny. However, this screen does not evaluate soil bearing strength, drainage, flood zones, land ownership, earthwork feasibility, or precise airspace dimensions, and elevation data reflect a 30 m smoothed model rather than site-specific surveys, so final suitability should incorporate additional geotechnical and regulatory assessments.

#### What this screen cannot tell us
This screen cannot assess engineering suitability beyond the ranked geometric and turbine-clearance metrics; for example, it does not evaluate soil bearing strength, drainage, flood risk, land ownership, or airspace restrictions, all of which are absent from the data. Elevation values are based on the 30 m Copernicus GLO-30 model smoothed over 90 m (e.g., rank 10 at 1584 m and rank 12 at 1769.7 m), which is too coarse for precise earthwork, and the ground_check column re-measures roughness with finer bare-earth data, flagging ranks 3, 6, 10, and 13 as rough and in need of closer inspection. Runway orientation was chosen for flatness (flattest mean slope rank 1 at 0.401%, steepest rank 15 at 0.619%) rather than prevailing wind alignment. Nearest turbine distances span from 1006 m (rank 14) to 9961 m (rank 7), with Part 77 penetrations zero across all sites, but no other obstacle data are included. Approach-surface dimensions are approximate simplifications, not exact FAA Part 77 values, and no cut‑and‑fill earthwork estimates or aircraft performance modeling at these elevations and temperatures are provided. The screen also does not incorporate land cover details, flood zones, wetlands, or other environmental constraints, leaving significant gaps for final site approval.

#### Recommended next checks
1. **Ground smoothness verification**: Sites ranked 3, 6, 10, and 13 are flagged "rough" by ground_check. Their ground_p95_slope_pct values (bare-earth re-measurement) are 2.27%, 2.31%, 3.84%, and 3.63% respectively. These sites require closer inspection with finer terrain data before being relied upon for a semi-prepared airstrip.  
2. **Turbine proximity assessment**: Facts computed indicate rank 14 is closest to a turbine at 1,006 m and rank 7 is farthest at 9,961 m. All nearest_turbine_m values fall within the max_dist_to_turbine_m setting of 10,000 m, but rank 14's proximity warrants confirmation of turbine clearance and approach surface compatibility for the very large cargo aircraft.  
3. **End-to-end grade variation**: Facts computed show the smallest end-to-end grade is rank 3 at 0.024% and the largest is rank 15 at 0.602%. This wide range (spanning from 0.024% to 0.602%) should be factored into site prioritization, with lower grades generally more favorable for a semi-prepared airstrip.  
4. **Mean slope distribution**: Facts computed indicate mean slope increases from 0.401% at rank 1 to 0.619% at rank 15. All 15 sites have mean_slope_pct below the max_slope_pct setting of 1.5%, but the steady rise across ranks 1–15 indicates a clear gradient that can guide prioritization.  
5. **Elevation model caveat**: Reported elevations (range 1,584 m to 1,769.7 m) derive from the 30 m Copernicus GLO-30 model, which includes buildings and trees and is smoothed over 90 m (facts computed: lowest elevation rank 10 at 1,584 m, highest rank 12 at 1,769.7 m). The ground_check column re-measures each site with finer bare-earth data; these raw elevations should not be used for precise engineering calculations without validation.

---
#### Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).

#### Comparison check
No range or higher/lower comparison in this report contradicts the data.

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

_From `thread_report.md` (2026-11-28 21:55), `traceability.csv` (2026-11-28 21:55), `test_cases.json` (2026-11-28 21:55)._

> Most PASS results confirm the model's numbers really reached the screen, since the screen already filters by them. REQ-003 (end-to-end grade) is the one independent check: it's measured after the screen runs.

_Illustrative requirements and model written for this demo; not Radia data._

#### Summary

11 requirements: 7 OK, 4 need attention (section 7). The screen, run with settings taken from the model, found 15 site(s).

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
| REQ-011 | none |

#### 2. Model validation (model vs. requirement text vs. code)

- **REQ-003**: model says strip.endToEndGradePct <= 1.2, but the requirement text says: "The elevation difference between the two ends of the airstrip shall not exceed 1.0% of its length."

#### 3. Screen settings derived from the model

| Setting | Value | Set by |
|---|---|---|
| strip_length_m | 1830 | REQ-001 |
| max_slope_pct | 1.5 | REQ-002 |
| allow_rough_pct | 5 | REQ-011 |
| min_turbine_clearance_m | 1000 | REQ-005 |
| max_dist_to_turbine_m | 10000 | REQ-006 |

#### 4. Verification against the screen's results

| Req | Result | Detail |
|---|---|---|
| REQ-001 | PASS | 15/15 sites meet strip.lengthM >= 1830 |
| REQ-002 | PASS (by design) | enforced by screen setting derived from REQ-002; every reported site satisfies it |
| REQ-003 | PASS | 15/15 sites meet strip.endToEndGradePct <= 1.2; under the text's 1.0 instead, 15/15 would pass |
| REQ-004 | PASS | 15/15 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | PASS | 15/15 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | PASS | 15/15 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |
| REQ-011 | PASS (by design) | enforced by screen setting derived from REQ-011; every reported site satisfies it |

#### 5. Test cases

8 accepted test case(s), saved in test_cases.json.

#### 6. Traceability matrix

| Req | Name | Model element | Satisfied by | Drives setting | Verification | Tests | Status |
|---|---|---|---|---|---|---|---|
| REQ-001 | Minimum strip length | MinStripLength | candidateSite.strip | strip_length_m | PASS | 1 | **OK** |
| REQ-002 | Maximum local grade | MaxLocalGrade | candidateSite.strip | max_slope_pct | PASS (by design) | 1 | **OK** |
| REQ-003 | Maximum end-to-end grade | MaxEndToEndGrade | candidateSite.strip | - | PASS | 1 | **INCONSISTENT** |
| REQ-004 | Clear approach | ClearApproach | candidateSite.approach | - | PASS | 1 | **OK** |
| REQ-005 | Turbine clearance | TurbineClearance | candidateSite | min_turbine_clearance_m | PASS | 1 | **OK** |
| REQ-006 | Proximity to wind farm | WindFarmProximity | candidateSite | max_dist_to_turbine_m | PASS | 1 | **OK** |
| REQ-007 | Land cover | SuitableLandCover | candidateSite | - | PASS (by design) | 1 | **OK** |
| REQ-008 | Access and drainage | - | - | - | NOT VERIFIED | 0 | **NEEDS REWRITE; GAP: not in model** |
| REQ-009 | Surface | - | - | - | NOT VERIFIED | 0 | **NEEDS REWRITE; GAP: not in model** |
| REQ-010 | Wind alignment | - | - | - | NOT VERIFIED | 0 | **GAP: not in model** |
| REQ-011 | Rough area allowance | RoughAreaAllowance | candidateSite.strip | allow_rough_pct | PASS (by design) | 1 | **OK** |

#### 7. What needs attention

- **REQ-003 (Maximum end-to-end grade)**: the model and the requirement text disagree; decide which is right, then fix the other.
- **REQ-008 (Access and drainage)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-009 (Surface)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-010 (Wind alignment)**: add it to the system model with a constraint the screen or a test can check.

## 5. Surrogate model (machine learning on the screen's runs)

_From `surrogate_report.md` (2026-11-28 21:56), `surrogate_runs.csv` (2026-11-28 20:07), `surrogate_trends.png` (2026-11-28 21:56)._

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

#### Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.80 and is off by 4.5 sites on average, against 0.60 for a straight-line model. The miss is similar across sizes: 4.7 sites when the real count is 0-5, 5.7 when it's 16+ (71 such runs to learn from).
- **Min separation between sites (m) matters most, closely followed by Max slope per 30 m square (%):** scrambling it drops R² by 1.83, versus 1.79 for the next setting. Across its range the average predicted site count goes from 48.6 to 11.3.
- **The real-screen check caught a bias:** the surrogate under-predicts at every length (by 5.4 sites on average): from 1,500 to 2,500 m it predicts 26.0 -> 24.4 sites, while the real screen finds 33 -> 26.

#### The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 99 (median 15).

#### Which model predicts best (5-fold cross-validation, on runs each model never saw)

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

#### Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Min separation between sites (m) | 1.83 (± 0.57) |
| 2 | Max slope per 30 m square (%) | 1.79 (± 0.49) |
| 3 | Max distance to a turbine (m) | 0.09 (± 0.02) |
| 4 | Min clearance from a turbine (m) | 0.03 (± 0.02) |
| 5 | Strip length (m) | 0.03 (± 0.02) |

#### How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 6.3 at 0.8 | 21.7 at 1.4 | 30.6 at 2 |
| Min separation between sites (m) | 48.6 at 2000 | 17.4 at 6000 | 11.3 at 10000 |
| Max distance to a turbine (m) | 17.0 at 3000 | 21.0 at 11500 | 23.1 at 20000 |
| Min clearance from a turbine (m) | 23.8 at 500 | 19.8 at 1750 | 19.0 at 3000 |
| Strip length (m) | 22.0 at 1500 | 20.2 at 2000 | 19.3 at 2500 |

![Surrogate trends](surrogate_trends.png)

#### Trade study: what if the strip had to be longer? (REQ-001)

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

#### Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.

## 6. Validation against the real world

_From `validation_report.md` (2026-11-28 20:09), `validation_runways.csv` (2026-11-28 20:09), `validation_picks.csv` (2026-11-28 20:09)._

#### Check 1: does the screen accept real runways?

Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own rules: would it fit a strip of the same length and direction within 150 m of it?

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 3/35 (9%) | 9/35 (26%) |
| Unpaved (turf, dirt, gravel), all rules | 1/13 (8%) | 4/13 (31%) |
| Paved, all rules | 2/22 (9%) | 5/22 (23%) |
| All runways, terrain only (land cover ignored) | 4/35 (11%) | 22/35 (63%) |

Paved runways are mapped as built-up, and the screen is right to keep new strips off built land, so the terrain-only row is the fairest test of the flatness rule.

#### Check 2: are the screen's picks really flat?

Every pick is measured again with USGS 3DEP bare-earth elevation (10 m, averaged to 30 m). The yardstick is the typical real runway, measured the same way (35 runways with data): median square 1.02%, roughest 5% of squares 2.01%, end to end 0.51%. A pick passes if its typical and roughest squares are no worse than that.

| Rule | Sites picked | As flat as a real runway | Roughest 5% of squares, worst pick % |
|---|---|---|---|
| Before (every square <= 1.5%) | 4 | 4/4 (100%) | 1.18 |
| After (smoothed, 5% may be rough) | 15 | 11/15 (73%) | 3.84 |

Every pick under the new rule:

| Rank | Screen's end-to-end % | 3DEP median square % | 3DEP roughest 5% % | 3DEP end-to-end % | As flat as a real runway |
|---|---|---|---|---|---|
| 1 | 0.19 | 0.54 | 1.01 | 0.16 | yes |
| 2 | 0.265 | 0.51 | 1.07 | 0.31 | yes |
| 3 | 0.024 | 1.19 | 2.27 | 0.09 | **no** |
| 4 | 0.337 | 0.5 | 1.35 | 0.37 | yes |
| 5 | 0.257 | 0.68 | 1.31 | 0.27 | yes |
| 6 | 0.422 | 0.94 | 2.31 | 0.56 | **no** |
| 7 | 0.382 | 0.58 | 1.17 | 0.4 | yes |
| 8 | 0.212 | 0.72 | 1.32 | 0.22 | yes |
| 9 | 0.356 | 0.55 | 0.98 | 0.37 | yes |
| 10 | 0.41 | 1.02 | 3.84 | 0.43 | **no** |
| 11 | 0.437 | 0.55 | 1.06 | 0.42 | yes |
| 12 | 0.452 | 0.6 | 0.98 | 0.47 | yes |
| 13 | 0.425 | 1.29 | 3.63 | 0.64 | **no** |
| 14 | 0.454 | 0.56 | 1.11 | 0.54 | yes |
| 15 | 0.602 | 0.74 | 1.04 | 0.63 | yes |

#### Every runway tested

| Airport | Runway | Surface | Length m | Before | After | 3DEP median square % | Why rejected (after) |
|---|---|---|---|---|---|---|---|
| 0CD5 Piñon Canyon Airport | 04/22 | GRVL | 1539 | no | no | 1.32 | too steep (28% of squares over 1.5%, steepest 2.06%); land cover (9% built-up) |
| 1CO5 Melon Field | 08/26 | ASPH-F | 1152 | no | no | 1.91 | too steep (29% of squares over 1.5%, steepest 2.05%) |
| 1CO5 Melon Field | 18/36 | GRVL-F | 762 | no | no | 1.75 | too steep (57% of squares over 1.5%, steepest 4.1%) |
| 5V4 Calhan Airport | 17/35 | TURF-GRVL-G | 1391 | no | no | 2.25 | too steep (52% of squares over 1.5%, steepest 7.66%) |
| CO00 Flagler Aerial Spraying Inc Airport | 14/32 | TURF-F | 1189 | no | no | 1.06 | too steep (34% of squares over 1.5%, steepest 4.7%) |
| CO00 Flagler Aerial Spraying Inc Airport | 17/35 | ASPH-F | 799 | no | no | 1.35 | too steep (28% of squares over 1.5%, steepest 3.36%) |
| CO80 Fowler Airport | 04/22 | ASPH | 988 | no | no | 1.02 | too steep (8% of squares over 1.5%, steepest 1.64%); land cover (46% built-up) |
| CO80 Fowler Airport | 12/30 | DIRT-P | 869 | no | no | 1.23 | too steep (6% of squares over 1.5%, steepest 1.75%); land cover (36% built-up) |
| K17V Haxtun Municipal Airport | 17/35 | TURF-DIRT-P | 503 | no | no | 1.09 | too steep (42% of squares over 1.5%, steepest 2.82%) |
| K2V5 Wray Municipal Airport | 17/35 | ASPH-G | 1646 | no | no | 2.08 | too steep (25% of squares over 1.5%, steepest 3.13%); land cover (57% built-up) |
| K2V6 Yuma Municipal Airport | 12/30 | ASPH-GRVL-F | 999 | no | no | 0.69 | too steep (8% of squares over 1.5%, steepest 2.3%); land cover (36% built-up) |
| K2V6 Yuma Municipal Airport | 16/34 | CONC-G | 1280 | no | no | 0.55 | land cover (56% built-up) |
| K7V5 Brush Municipal Airport | 07/25 | ASP | 1311 | no | no | 2.36 | too steep (42% of squares over 1.5%, steepest 3.8%); land cover (36% built-up) |
| K7V9 City of Las Animas Bent County Airport | 08/26 | ASP | 1180 | no | no | 0.26 | land cover (23% built-up) |
| KAKO Colorado Plains Regional Airport | 11/29 | ASP | 2134 | no | no | 2.71 | too steep (52% of squares over 1.5%, steepest 8.08%); land cover (52% built-up) |
| KFMM Fort Morgan Municipal Airport | 08/26 | GRE | 752 | no | no | 0.83 | land cover (5% built-up) |
| KFMM Fort Morgan Municipal Airport | 14/32 | CON | 1747 | no | no | 1.54 | too steep (51% of squares over 1.5%, steepest 2.79%); land cover (34% built-up) |
| KFMM Fort Morgan Municipal Airport | 17/35 | GRE | 1590 | no | no | 1.2 | too steep (36% of squares over 1.5%, steepest 2.75%); land cover (1% built-up) |
| KITR Kit Carson County Airport | 15/33 | CON | 1585 | no | no | 0.72 | land cover (40% built-up) |
| KLAA Southeast Colorado Regional Airport | 08/26 | ASP | 1524 | no | no | 1.54 | too steep (51% of squares over 1.5%, steepest 4.05%); land cover (34% built-up) |
| KLAA Southeast Colorado Regional Airport | 18/36 | CON | 1921 | no | no | 0.66 | land cover (63% built-up) |
| KLHX La Junta Municipal Airport | 08/26 | ASP | 2088 | no | no | 1.1 | land cover (43% built-up) |
| KLHX La Junta Municipal Airport | 12/30 | ASP | 1769 | no | no | 0.85 | land cover (48% built-up) |
| KLIC Limon Municipal Airport | 16/34 | CON | 1433 | no | no | 0.67 | land cover (37% built-up) |
| KSTK Sterling Municipal Airport | 04/22 | GVL | 856 | no | no | 0.84 | land cover (12% built-up) |
| KSTK Sterling Municipal Airport | 15/33 | ASP | 1585 | no | no | 1.19 | too steep (12% of squares over 1.5%, steepest 3.39%); land cover (50% built-up) |
| CO00 Flagler Aerial Spraying Inc Airport | 08/26 | TURF-F | 762 | yes | yes | 0.84 | - |
| K08 Holly Airport | 17/35 | GRVL-G | 1262 | no | yes | 0.62 | - |
| K17V Haxtun Municipal Airport | 08/26 | ASPH-P | 1177 | no | yes | 1.07 | - |
| K7V8 Julesburg Municipal Airport | 13/31 | ASP | 1250 | no | yes | 0.69 | - |
| K8V7 Springfield Municipal Airport | 17/35 | CON | 1524 | yes | yes | 0.37 | - |
| K9V7 Eads Municipal Airport | 17/35 | ASP | 1177 | yes | yes | 0.47 | - |
| KHEQ Holyoke Airport | 14/32 | ASP | 1524 | no | yes | 0.71 | - |
| US-8149 Clear Sky Ag Airport | 18/36 | Turf | 1463 | no | yes | 0.79 | - |
| US-8480 Maga Field | 17/35 | Dirt/Gravel | 1480 | no | yes | 0.69 | - |

#### Left out (0): end coordinates disagree with the listed length

None.

## Caveats across the project

- **A screening tool, not engineering.** 30 m elevation data, a simplified approach surface, and no soil,
  drainage, ownership or wind data. Every site needs a proper survey.
- **Validated on a small sample.** 35 real runways and one study area. The flatness fix was chosen on
  those same runways, and the ground check flags sites the screen's 30 m data can't judge.
- **LLM text is checked for invented numbers, not for reasoning.** The site report and the agent's
  explanations can still compare things wrongly; an engineer reviews them.
- **The agent is only as good as its goal and feedback.** It can't choose settings outside what the
  requirements allow, but it can spend rounds on small, unhelpful changes.
- **The digital thread uses stand-ins.** `requirements.json` stands in for Jama and the `.sysml` file for a
  SysML tool such as Genesys; there's no CAD or PLM link yet.
- **The surrogate model estimates.** It's least accurate where it saw few examples (large site counts and
  the default operating point), so decisions use real runs.
