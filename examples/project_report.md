# WindRunner airstrip screen: project report

_Built 2026-11-29 13:38 by `build_report.py` from the latest output of each step. The requirements and system model are illustrative, written for this demo; they are not Radia data._

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital thread connecting requirements and a system model to the screen; and a machine-learning surrogate model trained on the screen's own runs.

## At a glance

| Step | What it does | Latest result |
|---|---|---|
| 1. GIS screen | finds flat, open runway sites near the turbines | 15 sites; mean slope 0.401 to 0.619%; 31 spots rejected for a blocked approach; ground check: 11 flat, 4 rough |
| 2. Site report (LLM) | the LLM writes an engineer-facing report; the code checks its numbers | written by the LLM; number check passed; comparison check passed |
| 3. Agent tuner (LLM) | the LLM proposes settings; the code runs each trial | 7 trials; picked trial 5 (6 sites); the pick meets every modeled requirement |
| 4. Digital thread | requirements -> model -> screen -> verification -> tests -> traceability | 8 of 11 requirements OK; needs attention: REQ-003 (INCONSISTENT), REQ-008 (NEEDS REWRITE; GAP: not in model), REQ-009 (NEEDS REWRITE; GAP: not in model); 11 LLM-drafted tests accepted |
| 5. Surrogate model (ML) | a fast ML estimate of the screen, trained on its real runs | trained on 150 real runs; R² 0.80, off by 4.5 sites on average; Min separation between sites (m) matters most |
| 6. Validation | the screen against real runways, and its picks against bare-earth heights | real runways accepted: 4/35 before the fix, 22/35 after; picks as flat as a real runway: 4/4 before, 11/15 after |

**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the harness checks the LLM's work; an engineer approves anything that changes a requirement.

## 1. GIS screen: candidate sites

_From `run_settings.json` (2026-11-29 12:08), `windrunner_candidates.csv` (2026-11-29 12:09), `windrunner_candidates.png` (2026-11-29 12:08)._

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

_From `site_report.md` (2026-11-29 13:38)._

> Written by the LLM from the table above. The number check at the end confirms every number exists in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the comparisons critically.

#### Summary
Among the 15 screened sites, rank 1 achieves the flattest mean slope at 0.401%, well under the 1.5% maximum, while rank 15 is the steepest at 0.619%; similarly, rank 3 has the smallest end-to-end grade at 0.024% and rank 15 the largest at 0.602%, reflecting the full range of grade performance across the dataset. Wind coverage ranges from 97.1% at rank 5 to 99.8% at rank 3 for crosswinds at or below 20 knots, and earthwork requirements vary from 31,500 m³ at rank 8 to 249,300 m³ at rank 6, demonstrating the cost trade-offs across all candidates. All sites exceed the 5,000 m turbine separation minimum, though turbine proximity and ground roughness (flagged at ranks 3, 6, 10, 13) warrant closer engineering review.

#### Site-by-site notes

Rank 1 has the flattest mean slope (0.401%) and the second-lowest end-to-end grade (0.19%), with a moderate nearest-turbine distance of 2970 m and good wind coverage (98.0%). Its ground is flagged as flat, and it requires 33,300 m³ of earthwork. Rank 2 is slightly steeper in mean slope (0.457%) and has a higher end-to-end grade (0.265%), but still maintains a flat ground check and the second-best wind coverage (99.6%); it requires the second-most earthwork (41,800 m³) and has a nearest turbine at 7093 m. Rank 3 has the smallest end-to-end grade (0.024%) and the best wind coverage (99.8%), but its mean slope is the third-flattest at 0.474% and its ground is classified as rough, requiring 120,500 m³ of earthwork. Rank 4 has a mean slope of 0.49% and an end-to-end grade of 0.337%, with a flat ground check and good wind coverage (99.6%), but it requires substantial earthwork (56,700 m³) and has a nearest turbine at 4924 m. Rank 5 has the least wind coverage of any site (97.1%) and a mean slope of 0.491%, but its ground is flat and its end-to-end grade is moderate (0.257%); it requires 83,400 m³ of earthwork and has a nearest turbine at 4640 m. Rank 6 has a relatively high mean slope (0.5%) and the roughest ground (p95 slope of 3.84%), with a rough ground check; its end-to-end grade is 0.422% and it requires the most earthwork (249,300 m³), with a nearest turbine at 5844 m. Rank 7 has a mean slope of 0.5% and a flat ground check, with the farthest nearest-turbine distance (9961 m) and good wind coverage (99.7%); its end-to-end grade is 0.382% and earthwork is 38,200 m³. Rank 8 has a mean slope of 0.513% and the least earthwork requirement (31,500 m³), with a flat ground check and good wind coverage (99.7%), and a moderate nearest-turbine distance of 4375 m; its end-to-end grade is 0.212%. Rank 9 has the smoothest ground of the rough-set (p95 slope of 0.98%) and a flat ground check, but its mean slope is 0.53% and its end-to-end grade is 0.356%; it requires 59,800 m³ of earthwork and has a nearest turbine at 1922 m with good wind coverage (99.1%). Rank 10 has the roughest ground (p95 slope of 3.84%) and the lowest elevation (1584 m), with a rough ground check and a relatively high mean slope (0.542%); its end-to-end grade is 0.41% and it requires 106,600 m³ of earthwork, with a nearest turbine at 1465 m and wind coverage of 97.5%. Rank 11 has a mean slope of 0.551% and a flat ground check, with a moderate end-to-end grade (0.437%) and wind coverage of 99.4%; it requires 45,700 m³ of earthwork and has a nearest turbine at 8880 m. Rank 12 has the highest elevation (1769.7 m) and a mean slope of 0.578%, with a flat ground check and moderate earthwork (57,400 m³); its end-to-end grade is 0.452% and its nearest turbine is at 7270 m. Rank 13 has a high mean slope (0.59%) and the second-roughest ground (p95 slope of 3.63%), with a rough ground check; its end-to-end grade is 0.425% and it requires 132,600 m³ of earthwork, with a nearest turbine at 8250 m and wind coverage of 98.0%. Rank 14 has the closest nearest-turbine distance (1006 m) and a relatively high mean slope (0.607%), but its ground is flagged as flat and its end-to-end grade is 0.454%; it requires 92,700 m³ of earthwork and has wind coverage of 97.1%. Rank 15 has the steepest mean slope (0.619%) and the largest end-to-end grade (0.602%), with a flat ground check; its nearest turbine is at 2858 m, it requires 43,500 m³ of earthwork, and it has wind coverage of 98.0%.

_(The model ran out of thinking room twice here, so this section was written with thinking off, which makes more mistakes. The checks below cover it like the rest.)_

#### Trade-offs between the top sites

The comparison scope is the top 5 sites ranked by mean slope (ranks 1–5, ordered flattest to steepest per the computed ranking 1, 2, 3, 4, 5). Rank 1 has the flattest mean slope of all 15 sites at 0.401% and the second-least earthwork requirement at 33,300 m³ (per the earthwork ranking where rank 8 is least and rank 1 is second-least); its turbine distance of 2,970 m is the 5th closest of all 15 sites, and its wind coverage of 98.0% is the 4th best of all 15 sites. However, its end-to-end grade of 0.19% is higher than the smallest grade of all 15 sites, which belongs to rank 3 at 0.024%. Rank 3 has the third-flattest mean slope (0.474%) of all 15 sites, the best wind coverage at 99.8% (the best of all 15 sites), and the smallest end-to-end grade (0.024%), but it is flagged as rough in ground_check (one of ranks 3, 6, 10, 13) and has the highest earthwork of the top 5 sites at 120,500 m³. Rank 4 has wind coverage of 99.6% and a turbine distance of 4,924 m, but a steeper mean slope (0.49%) and the largest end-to-end grade (0.337%) among the top 5. Rank 5 has the lowest wind coverage of all 15 sites at 97.1% (the least covered), the most earthwork among the top 5 at 83,400 m³, and an end-to-end grade of 0.257%; its mean slope of 0.491% is only marginally steeper than rank 4 and its turbine distance of 4,640 m is comparable. Across the five, mean slope ranges from 0.401% to 0.491%, end-to-end grade from 0.024% to 0.337%, wind coverage from 97.1% to 99.6%, earthwork from 33,300 m³ to 120,500 m³, and turbine distance from 2,970 m to 9,648 m; rank 1 excels in flatness and earthwork economy, rank 3 minimizes grade and maximizes wind coverage at the cost of rough ground and high earthwork, and ranks 4–5 represent a trade-off between wind coverage quality and slope steepness/earthwork volume.

#### What this screen cannot tell us
This screen cannot determine operational suitability for the very large cargo aircraft beyond the provided rankings and basic ground metrics; it does not model aircraft performance at specific elevation and temperature conditions, nor does it assess soil conditions, drainage, flood risk, or exact airspace dimensions. Elevation data relies on the 30 m Copernicus GLO-30 model (includes buildings and trees, smoothed over 90 m), which is too coarse for engineering—the ground_check column re-measures sites with finer bare-earth data but this information is not carried forward in the screen. Runway orientation was selected based on ground flatness, not prevailing wind coverage, and the approximate Part 77 approach surface dimensions may not match exact FAA values. Among the 15 ranked sites, mean slope values include 0.401% at rank 1 and 0.619% at rank 15; end-to-end grade values include 0.024% at rank 3 and 0.602% at rank 15; nearest turbine distances include 1006 m at rank 14 and 9961 m at rank 7; wind coverage at a 20 kt crosswind limit includes 97.1% at rank 5 and 99.8% at rank 3; earthwork to grade the strip includes 31,500 m³ at rank 8 and 249,300 m³ at rank 6. The ground_check column flags ranks 3, 6, 10, and 13 as rough. Uncertainty remains regarding how these metrics translate to actual operational suitability, as the screen cannot evaluate site-specific soil, drainage, or flood data, and the dataset does not include precise wind rose information for the aircraft's operational envelope.

#### Recommended next checks
1. **Ground roughness validation**: The ground_check column flags ranks 3, 6, 10, and 13 as "rough." Re‑measure ground_p95_slope_pct with project‑grade data: rank 3 = 2.27%, rank 6 = 2.31%, rank 10 = 3.84%, rank 13 = 3.63%. These local roughness values exceed typical runway smoothness and require engineering review before relying on the strip for a very large cargo aircraft.  
2. **Earthwork cost screening**: Per computed facts, rank 8 requires the least earthwork (31,500 m³) and rank 6 requires the most (249,300 m³); earthwork increases from rank 8 through the sequence 8, 1, 7, 2, 15, 11, 4, 12, 9, 5, 14, 10, 3, 13, 6. Budget‑critical selections should prioritize lower‑volume sites unless other constraints dominate.  
3. **Turbine proximity review**: Per computed facts, rank 14 is closest to a turbine at 1,006 m and rank 7 is farthest at 9,961 m; the sequence from closest to farthest is ranks 14, 10, 9, 15, 1, 8, 5, 4, 6, 2, 12, 13, 11, 3, 7. Rank 14 sits at the 1,000 m minimum clearance threshold; verify compliance with wind farm separation policies.  
4. **Wind coverage assessment**: Per computed facts, wind coverage at a 20 kt crosswind limit ranges from 97.1% (rank 5) to 99.8% (rank 3); the coverage order from least to best is ranks 5, 14, 10, 1, 6, 13, 15, 9, 11, 2, 4, 7, 8, 12, 3. For very large cargo aircraft, confirm that 97.1% coverage meets operational crosswind minimums; rank 5 candidates may need supplemental wind rose analysis.  
5. **Mean slope confirmation**: Per computed facts, mean slope is flattest at rank 1 (0.401%) and steepest at rank 15 (0.619%), well below the 1.5% screening threshold; the order from flattest to steepest is ranks 1 through 15. However, ground_p95_slope_pct reveals local roughness not captured by mean slope; ranks 10 (3.84%) and 13 (3.63%) need particular attention per recommendation 1.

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

_From `thread_report.md` (2026-11-29 13:36), `traceability.csv` (2026-11-29 13:36), `test_cases.json` (2026-11-29 13:36)._

> Most PASS results confirm the model's numbers really reached the screen, since the screen already filters by them. REQ-003 (end-to-end grade) is the one independent check: it's measured after the screen runs.

_Illustrative requirements and model written for this demo; not Radia data._

#### Summary

11 requirements: 8 OK, 3 need attention (section 7). The screen, run with settings taken from the model, found 15 site(s).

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

**Suggested rewrites (LLM; an engineer must approve before changing the requirement):**

- **REQ-008**: The airstrip shall be located within [TBD: maximum distance] of existing roads and shall provide drainage capacity to prevent water accumulation exceeding [TBD: depth] under [TBD: design storm intensity]. _(Merges the original compound requirement into one measurable statement. Replaced 'should' with 'shall', and quantified 'reasonably close' and 'adequate' using [TBD] placeholders for distance, water depth, and storm intensity.)_
- **REQ-009**: The airstrip surface shall support WindRunner aircraft loading with a minimum bearing capacity of [TBD: kPa]. _(Replaced vague 'suitable' with measurable 'minimum bearing capacity in kPa'. [TBD] placeholder for the specific capacity value, to be decided based on WindRunner specifications.)_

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
| REQ-010 | PASS | 15/15 sites meet strip.windCoveragePct >= 95 |
| REQ-011 | PASS (by design) | enforced by screen setting derived from REQ-011; every reported site satisfies it |

#### 5. Test cases

20 accepted test case(s), saved in test_cases.json.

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
| REQ-010 | Wind alignment | WindCoverage | candidateSite.strip | - | PASS | 2 | **OK** |
| REQ-011 | Rough area allowance | RoughAreaAllowance | candidateSite.strip | allow_rough_pct | PASS (by design) | 2 | **OK** |

#### 7. What needs attention

- **REQ-003 (Maximum end-to-end grade)**: the model and the requirement text disagree; decide which is right, then fix the other.
- **REQ-008 (Access and drainage)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-009 (Surface)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.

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

## 7. Evals and decisions

_From `eval_results.json` (2026-11-29 13:27)._

Each eval writes the site report several times and scores every run with the project's own checks. Rows marked (re-scored) are the same saved reports, scored again after the checks improved.

| Eval | Model | Data | Wrong comparisons per report (range) | Failed runs |
|---|---|---|---|---|
| before lessons | nemotron-3.5-lightning-30b-a3b | latest screen run | 2.6 (0-5) | 0/5 |
| before lessons (frozen data) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.17 (0-1) | 0/6 |
| after lessons L1+L2 (frozen data) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 1.5 (0-5) | 0/6 |
| before lessons (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.0 (0-0) | 0/6 |
| after lessons L1+L2 (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.83 (0-3) | 0/6 |
| before lessons (re-scored) | nemotron-3.5-lightning-30b-a3b | latest screen run | 2.2 (0-5) | 0/5 |
| model: nemotron-3-ultra-550b (frozen data) | nemotron-3-ultra-550b-a55b | frozen snapshot | 3.5 (2-5) | 0/4 |
| model: nemotron-3-ultra-550b (frozen data) (re-scored) | nemotron-3-ultra-550b-a55b | frozen snapshot | 1.0 (1-1) | 0/4 |
| before lessons (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.0 (0-0) | 0/6 |
| after lessons L1+L2 (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.83 (0-3) | 0/6 |
| before lessons (re-scored) | nemotron-3.5-lightning-30b-a3b | latest screen run | 1.0 (0-3) | 0/5 |
| before lessons (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.0 (0-0) | 0/6 |
| after lessons L1+L2 (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.83 (0-3) | 0/6 |
| model: nemotron-3-ultra-550b (frozen data) (re-scored) | nemotron-3-ultra-550b-a55b | frozen snapshot | 1.0 (0-3) | 0/4 |
| before lessons (re-scored) | nemotron-3.5-lightning-30b-a3b | latest screen run | 1.0 (0-3) | 0/5 |

**Recent decisions** (newest first; every one is in `change_log.jsonl`):

- 2026-11-29 13:31, note, by engineer: Ask agent fix: it answered "what if the clearance were 500 m?" from the site list and wrongly said every requirement still passes; lowering the setting below 1,000 m breaks REQ-005 whatever the sites are. Its instructions now send changed-setting questions to the what_if tool, and the eval now requires that tool for that question. Re-run: 8/8.
- 2026-11-29 13:30, eval, by engineer: ask agent: 8/8 questions answered right; model nvidia/nemotron-3.5-lightning-30b-a3b
- 2026-11-29 13:27, note, by engineer: Final eval reading (all reports re-scored with the final checks): 0.45 wrong comparisons per report without lessons (11 reports), 0.83 with L1+L2 (6), 1.00 for nemotron-3-ultra-550b with lessons (4). With a spread of 1.1 per report, about 19 runs per condition would be needed to see a difference of 1; none of these differ meaningfully. The bigger model first scored 3.5, but nearly all of that was the checker misreading its richer wording (ordinals like 'second-smallest', non-breaking hyphens, '9 648' with a narrow space). The mistral-large-4 comparison was stopped by a low-memory shutdown and not rerun.
- 2026-11-29 13:27, eval, by engineer: before lessons (re-scored): 1.0 wrong comparisons per report (range 0-3), 0 failed of 5 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 0 approved lesson(s)
- 2026-11-29 13:27, eval, by engineer: model: nemotron-3-ultra-550b (frozen data) (re-scored): 1.0 wrong comparisons per report (range 0-3), 0 failed of 4 runs; model nvidia/nemotron-3-ultra-550b-a55b; 2 approved lesson(s)
- 2026-11-29 13:26, eval, by engineer: after lessons L1+L2 (frozen data) (re-scored): 0.83 wrong comparisons per report (range 0-3), 0 failed of 6 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 2 approved lesson(s)
- 2026-11-29 13:26, eval, by engineer: before lessons (frozen data) (re-scored): 0.0 wrong comparisons per report (range 0-0), 0 failed of 6 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 0 approved lesson(s)
- 2026-11-29 13:24, eval, by engineer: before lessons (re-scored): 1.0 wrong comparisons per report (range 0-3), 0 failed of 5 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 0 approved lesson(s)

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
