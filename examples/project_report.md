# WindRunner airstrip screen: project report

_Built 2026-12-20 10:33 by `build_report.py` from the latest output of each step. The requirements and system model are illustrative, written for this demo; they are not Radia data._

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital thread connecting requirements and a system model to the screen; and a machine-learning surrogate model trained on the screen's own runs.

## At a glance

| Step | What it does | Latest result |
|---|---|---|
| 1. GIS screen | finds flat, open runway sites near the turbines | 15 sites; mean slope 0.401 to 0.68%; 66 spots rejected for a blocked approach; ground check: 12 flat, 3 rough; soil check: 13 dry, 2 unsurveyed |
| 2. Site report (LLM) | the LLM writes an engineer-facing report; the code checks its numbers | written by the LLM; number check passed; comparison check flagged 6 wrong comparison(s) |
| 3. Agent tuner (LLM) | the LLM proposes settings; the code runs each trial | 7 trials; picked trial 3 (15 sites); the pick meets every modeled requirement |
| 4. Digital thread | requirements -> model -> screen -> verification -> tests -> traceability | 9 of 12 requirements OK; needs attention: REQ-003 (INCONSISTENT), REQ-008 (NEEDS REWRITE; GAP: not in model), REQ-009 (NEEDS REWRITE; GAP: not in model); 12 LLM-drafted tests accepted |
| 5. Surrogate model (ML) | a fast ML estimate of the screen, trained on its real runs | trained on 150 real runs; R² 0.79, off by 4.4 sites on average; Max slope per 30 m square (%) matters most |
| 6. Validation | the screen against real runways, and its picks against bare-earth heights | real runways accepted: 4/35 before the fix, 22/35 after (held-out runways: 45/65 after); picks as flat as a real runway: 4/4 before, 12/15 after |

**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the harness checks the LLM's work; an engineer approves anything that changes a requirement.

## 1. GIS screen: candidate sites

_From `run_settings.json` (2026-12-20 09:12), `windrunner_candidates.csv` (2026-12-20 09:12), `windrunner_candidates.png` (2026-12-20 09:12)._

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
| allow_wet_pct | 5 |

34.36% of the area is flat and open enough; a runway fits around 160,388 possible center points; 66 spots were rejected because a turbine blocked the approach.

**Candidate sites** (ranked by flatness; the ground check re-measures each one with USGS bare-earth data, see `ground_check.py`; the soil check asks the USDA soil survey whether it floods, see `soil.py`):

| Rank | Runway | Heading | Mean slope % | End-to-end grade % | Elevation m | Nearest turbine m | Blocking turbines | Ground check | Soil check | Lat, lon |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10/28 | 105° | 0.401 | 0.19 | 1,649.4 | 2,970 | 0 | flat | dry | 39.26399, -103.36603 |
| 2 | 02/20 | 15° | 0.457 | 0.265 | 1,653.2 | 7,093 | 0 | flat | dry | 39.11383, -103.65091 |
| 3 | 08/26 | 75° | 0.491 | 0.257 | 1,686.5 | 4,640 | 0 | flat | dry | 39.08212, -103.71533 |
| 4 | 10/28 | 105° | 0.5 | 0.422 | 1,652.2 | 5,844 | 0 | **rough** | dry | 39.27174, -103.75222 |
| 5 | 15/33 | 150° | 0.5 | 0.382 | 1,649.7 | 9,961 | 0 | flat | dry | 39.06963, -103.63857 |
| 6 | 15/33 | 150° | 0.513 | 0.212 | 1,685.1 | 4,375 | 0 | flat | unsurveyed | 39.18150, -103.68261 |
| 7 | 12/30 | 120° | 0.533 | 0.292 | 1,697.8 | 6,578 | 0 | flat | dry | 39.28476, -103.86190 |
| 8 | 02/20 | 15° | 0.574 | 0.055 | 1,730.9 | 9,588 | 0 | **rough** | dry | 39.43686, -103.88104 |
| 9 | 15/33 | 150° | 0.578 | 0.452 | 1,769.7 | 7,270 | 0 | flat | dry | 39.06802, -103.84042 |
| 10 | 08/26 | 75° | 0.607 | 0.454 | 1,621.9 | 1,006 | 0 | flat | dry | 39.31169, -103.35587 |
| 11 | 18/36 | 0° | 0.608 | 0.537 | 1,634.0 | 5,739 | 0 | flat | unsurveyed | 39.27339, -103.65690 |
| 12 | 10/28 | 105° | 0.619 | 0.602 | 1,664.7 | 2,858 | 0 | flat | dry | 39.26522, -103.43555 |
| 13 | 02/20 | 15° | 0.622 | 0.387 | 1,603.1 | 1,698 | 0 | flat | dry | 39.40965, -103.38284 |
| 14 | 16/34 | 165° | 0.647 | 0.143 | 1,677.2 | 1,943 | 0 | **rough** | dry | 39.41199, -103.53890 |
| 15 | 03/21 | 30° | 0.68 | 0.508 | 1,697.6 | 1,226 | 0 | flat | dry | 39.30143, -103.51754 |

![Candidate sites](windrunner_candidates.png)

_Cyan: candidate runways, numbered by flatness. Black dots: turbines. Light orange: anywhere a strip fits._

## 2. Site report (written by the LLM)

_From `site_report.md` (2026-12-20 10:33)._

> Written by the LLM from the table above. The number check at the end confirms every number exists in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the comparisons critically.

#### Summary
Among the 15 ranked sites, the flattest mean slope is rank 1 at 0.401% and the steepest is rank 15 at 0.68%, verified against the full dataset; rank 13 has the lowest elevation at 1,603.1 m, rank 9 the highest at 1,769.7 m, rank 10 the closest to a turbine at 1,006 m, and rank 5 the farthest at 9,961 m. Ten of the 15 sites pass both flat and dry checks (ranks 1, 2, 3, 5, 7, 9, 10, 12, 13, 15), though ranks 4, 8, and 14 are flagged as rough ground, and sites 6 and 11 have unsurveyed soil. All relative claims herein are defined against this 15-site ranked dataset, and the data cannot assess soil bearing strength, official flood zones, or land ownership.

#### Site-by-site notes

Rank 1 has the flattest mean slope at 0.401% and the second-least earthwork at 33,300 m³; its ground is flagged flat and soil is dry, making it a strong candidate despite being 2,970 m from the nearest turbine. Rank 2 is nearly as flat at 0.457% with dry soil and flat ground, but its earthwork of 41,800 m³ is higher than rank 1 and it is 7,093 m from turbines; its 0.265% end-to-end grade is moderate. Rank 3 has a mean slope of 0.491% and is flagged flat with dry soil, but its roughest-5% slope of 1.31% and 83,400 m³ of earthwork are among the highest; it also has the least wind coverage at 97.1%. Rank 4 has the steepest mean slope at 0.50% and the most earthwork at 249,300 m³; its ground is flagged rough and soil is dry, requiring closer review despite a 0.422% end-to-end grade. Rank 5 has a mean slope of 0.50% and dry soil with flat ground, but its 0.382% end-to-end grade and 38,200 m³ of earthwork are notable; it is 9,961 m from the nearest turbine, the farthest of any site. Rank 6 has the least earthwork at 31,500 m³ and a mean slope of 0.513% with flat ground and dry soil; however, 8% of its strip is marked as soil unsurveyd, and its roughest-5% slope is 1.32%, warranting caution. Rank 7 has a mean slope of 0.533% and is flagged flat with dry soil; its 0.292% end-to-end grade and 93,800 m³ of earthwork are moderate, and it is 6,578 m from turbines. Rank 8 has the second-roughest ground at 2.97% for the roughest 5% and the second-smallest end-to-end grade at 0.055%, but its mean slope of 0.574% and 156,400 m³ of earthwork are high; its ground_check flag is rough, and soil is dry. Rank 9 has the smoothest roughest-5% slope at 0.98% and the highest elevation at 1,769.7 m, with a mean slope of 0.578% and dry soil flagged as flat; its 0.452% end-to-end grade and 57,400 m³ of earthwork are moderate, and it is 7,270 m from turbines. Rank 10 is closest to a turbine at 1,006 m and has a mean slope of 0.607% with flat ground and dry soil; its 0.454% end-to-end grade and 92,700 m³ of earthwork are notable, and its ground_check is flat. Rank 11 has the steepest roughest-5% slope at 1.18% (though still under the 1.5% allowance) and 18% of its soil marked as unsurveyed; its mean slope is 0.608% and it has the largest end-to-end grade at 0.537%, with ground flagged flat but soil_check marked unsurveyed due to the high unsurveyed percentage. Rank 12 has a mean slope of 0.619% and flat ground with dry soil, but its end-to-end grade of 0.602% is the largest in the set and its earthwork of 43,500 m³ is high; it is 2,858 m from turbines. Rank 13 has the lowest elevation at 1,603.1 m and flat ground with dry soil, but its mean slope of 0.622% and end-to-end grade of 0.387% are among the higher values; its earthwork of 50,800 m³ is moderate. Rank 14 has a mean slope of 0.647% and the second-best wind coverage at 99.8%, with flat ground and dry soil; its 0.143% end-to-end grade is small and its earthwork of 163,500 m³ is high, and it is 1,943 m from turbines. Rank 15 has the steepest mean slope at 0.68% and the largest end-to-end grade at 0.508%, but its ground is flagged flat and soil is dry; its earthwork of 92,900 m³ is moderate, and it is 1,226 m from turbines.

_(The model ran out of thinking room twice here, so this section was written with thinking off, which makes more mistakes. The checks below cover it like the rest.)_

#### Trade-offs between the top sites
Among the top five sites ranked by mean slope (ranks 1–5) within the 15-site ranked dataset, trade-offs between gradient, earthwork, turbine proximity, and wind coverage are prominent; rank 1 provides the flattest mean slope at 0.401% (the flattest across all 15 sites, per computed fact) and has 33,300 m³ of earthwork (with only rank 6 having less at 31,500 m³, per the computed earthwork ranking from least to most), but carries a moderate end-to-end grade of 0.19% and a nearest turbine distance of 2,970 m; rank 2 improves wind coverage to 99.6% and has 41,800 m³ of earthwork at the expense of a steeper mean slope (0.457%) and a higher end-to-end grade of 0.265%; rank 3 records the lowest wind coverage at 97.1% (the least covered site across all 15, per computed fact) and has 83,400 m³ of earthwork, yet achieves a relatively low end-to-end grade of 0.257% and a moderate turbine distance of 4,640 m; rank 4 is flagged as rough in ground_check, has the greatest earthwork at 249,300 m³ (the maximum across all sites, per computed fact) and a steep end-to-end grade of 0.422%, though it maintains flat ground and dry soil; rank 5 achieves 99.7% wind coverage and 38,200 m³ of earthwork (with only ranks 6 and 1 having less at 31,500 and 33,300 m³ respectively, per computed ranking from least to most earthwork), but has the farthest turbine distance of 9,961 m (the farthest across all sites, per computed fact) and a mean slope of 0.5%, consistent with the computed gradient ranking from flattest (rank 1, 0.401%) to steepest (rank 15, 0.68%). These trade-offs illustrate dataset-wide computed patterns: mean slope increases monotonically from rank 1 (0.401%) to rank 15 (0.68%), earthwork decreases from rank 4 (249,300 m³) to rank 6 (31,500 m³), and wind coverage ranges from 97.1% (rank 3) to 99.8% (rank 14), with the top five sites spanning 97.1% to 99.7% coverage; all relative claims are bounded by the full 15-site ranked dataset, and the screen does not model aircraft performance, soil bearing strength, official flood zones, or land ownership.

#### What this screen cannot tell us

The screening tool relies on quantified thresholds, but many site‑specific factors fall outside its deterministic scope; for instance, mean slope is steepest at 0.68% (rank 15) and flattest at 0.401% (rank 1), yet elevation ranges from 1603.1 m (rank 13) to 1769.7 m (rank 9), end‑to‑end grade from 0.055% (rank 8) to 0.602% (rank 12), and nearest turbine distance from 1006 m (rank 10) to 9961 m (rank 5), so a site’s advantage in one metric does not transfer to others. Earthwork to grade the strip varies from 31 500 m³ (rank 6) to 249 300 m³ (rank 4), but this figure is a rough comparison, not a design or cost estimate. Wind coverage at a 20‑knot crosswind limit spans 97.1% (rank 3) to 99.8% (rank 14), though runway orientation was selected for flatness, not prevailing winds. All 15 sites record zero part 77 penetrations, yet the approach‑surface dimensions are approximate and not the exact FAA Part 77 values. No sites have wet soil (0 of 15), but 2 sites (ranks 6 and 11) have more than 5% of their strip unsurveyed, leaving soil suitability uncertain, and 3 sites (ranks 4, 8, 14) are flagged as rough by the ground check, requiring closer engineering review. Ten of 15 sites pass both the flat‑and‑dry checks (ranks 1, 2, 3, 5, 7, 9, 10, 12, 13, 15), while the remaining 5 fail at least one criterion. The model uses a 30 m GLO‑30 elevation surface smoothed over 90 m, which is too coarse for engineering design, and the screen cannot address soil bearing strength, official flood zones, wetlands, land ownership, roads, power lines, or airspace requirements, nor does it model aircraft performance at specific elevation and temperature conditions.

#### Recommended next checks
1. **Turbine distance**: Rank 10 has the nearest turbine at 1,006 m; rank 5 has the farthest at 9,961 m. All 15 sites fall within the 10,000 m maximum separation configured for this screen, but rank 10 is near the 1,000 m minimum turbine clearance threshold; verify with project-specific approach-surface modeling.  
2. **Ground roughness**: The ground_check column flags ranks 4, 8, and 14 as rough. Rank 8 has the roughest 5% ground slope at 2.97% (rank 9 smoothest at 0.98%). Direct site survey is recommended for any candidate where a compacted semi-prepared surface is required, as the bare-earth re-measurement may differ from initial assessments.  
3. **Earthwork volume**: Estimated earthwork to grade the strip ranges from 31,500 m³ (rank 6) to 249,300 m³ (rank 4). Rank 6 requires the least work; however, this figure is a rough comparison between sites and should not be used for final cost estimation without site-specific takeoffs.  
4. **Soil survey gaps**: Ranks 6 and 11 have >5% of the strip unsurveyed (soil_unsurveyed_pct). Conduct targeted soil survey coverage for these percentages to confirm bearing capacity and flood risk, despite soil_check marking them dry or unsurveyed.  
5. **Wind coverage**: Wind coverage at a 20 kt crosswind limit varies from 97.1% (rank 3) to 99.8% (rank 14). For very large cargo aircraft operations, confirm the selected site's coverage meets mission requirements; ranks 3 and 10 (98.0%) represent the lower end of the 15-site range.

---
#### Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).

#### Comparison check
6 comparison(s) in this report contradict the data:

- "steepest mean slope at 0.50%": the steepest mean_slope_pct is 0.68
- "roughest ground at 2.97%": the second-roughest ground_p95_slope_pct is 2.31
- "smallest end-to-end grade at 0.055%": the second-smallest end_to_end_grade_pct is 0.143
- "steepest rough-share slope at 1.18%": the steepest ground_p95_slope_pct is 2.97
- "largest end-to-end grade at 0.537%": the largest end_to_end_grade_pct is 0.602
- "largest end-to-end grade at 0.508%": the largest end_to_end_grade_pct is 0.602

## 3. Agent tuner (the LLM tunes the settings)

_From `agent_summary.md` (2026-12-20 09:19), `agent_trace.json` (2026-12-20 09:19), `agent_best_sites.png` (2026-12-20 09:19)._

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
| 0 | 1.5 | 5000 | 10000 | 1000 | 15 | 0.68 | baseline: default settings |
| 1 | 1.5 | 5000 | 5000 | 1000 | 15 | 0.762 | Restricting max distance to turbines to 5000 m tests whether sites closer to the wind farm can be found while still meeting the ≥6 site goal and slope constraints. |
| 2 | 1.0 | 5000 | 5000 | 1000 | 5 | 0.619 | Trial 1 used max_slope_pct=1.5 (the REQ-002 maximum) and still achieved 15 sites with worst_mean_slope_pct=0.762 and worst_end_to_end_grade_pct=0.65, both comfortably under the goal's 1.0% thresholds. Setting max_slope_pct=1.0 tests whether the tool can directly enforce the stricter average slope under 1.0% requirement via the setting itself, while preserving the turbine-proximate site distribution established in Trial 1. |
| 3 | 1.5 | 5000 | 3000 | 1000 | 15 | 0.903 | Trial 1 demonstrated that reducing max_dist_to_turbine_m from 10000 to 5000 m maintained all 15 sites with worst_mean_slope_pct=0.762 and worst_end_to_end_grade_pct=0.65 (both under the 1.0% goal thresholds) while halving median turbine distance to 2563 m. Testing max_dist_to_turbine_m=3000 m further optimizes turbine proximity as preferred, while verifying the site count remains ≥6 and slope/grade constraints are still satisfied. |
| 4 | 1.5 | 2000 | 3000 | 1000 | 15 | 0.729 | Trial 3 confirmed that max_dist_to_turbine_m=3000 m with max_slope_pct=1.5 achieves ≥6 sites with all average slopes under 1.0% (worst=0.903) and end-to-end grades under 1.0% (worst=0.643), while minimizing turbine distance (median=1704 m). The remaining setting to explore is min_separation_m, currently at 5000 m. Reducing it to the minimum 2000 m tests whether allowing reported sites to be closer together maintains the goal constraints and site count, or affects turbine proximity. |
| 5 | 1.5 | 2000 | 3000 | 2000 | 15 | 0.85 | Trial 4 established that max_slope_pct=1.5, min_separation_m=2000, max_dist_to_turbine_m=3000 yields 15 sites with all average slopes under 1.0% (worst=0.729) and end-to-end grades under 1.0% (worst=0.663), with median turbine distance 1896 m. Testing min_turbine_clearance_m=2000 isolates the effect of the turbine proximity clearance constraint while preserving the proven slope and distance settings, verifying whether the ≥6 site goal and slope/grade thresholds remain satisfied with slightly stricter turbine clearance. |
| 6 | 1.5 | 2000 | 3000 | 3000 | 4 | 1.08 | Trial 5 confirmed that max_slope_pct=1.5, min_separation_m=2000, max_dist_to_turbine_m=3000, min_turbine_clearance_m=2000 achieves all goals with 15 sites, worst mean slope 0.85%, worst end-to-end grade 0.746%, and median turbine distance 2445 m. Testing min_turbine_clearance_m=3000 (the maximum allowed) isolates the effect of the strictest turbine proximity clearance while preserving the proven slope and distance settings, verifying whether the ≥6 site goal and slope/grade thresholds remain satisfied. |

**Agent's pick:** trial 3. Trial 3 achieved all goal constraints with 15 sites, worst mean slope 0.903% and worst end-to-end grade 0.643%, both under the 1.0% thresholds, while yielding the closest median turbine distance (1704 m) among all valid trials. All other trials either failed the ≥6 site requirement (Trials 2, 6), violated slope/grade limits (Trial 6), or maintained acceptable metrics but with significantly farther turbine proximity (Trials 0, 1, 4, 5).

**Requirements check of the pick** (by the digital thread, against `windrunner_ground_ops.sysml`): no modeled requirement fails.

| Requirement | Rule | Result | Detail |
|---|---|---|---|
| REQ-001 | `strip.lengthM >= 1830` | PASS | 15/15 sites meet strip.lengthM >= 1830 |
| REQ-002 | `strip.maxPointGradePct <= 1.5` | PASS (by design) | the run's max_slope_pct was 1.5, within strip.maxPointGradePct <= 1.5 |
| REQ-010 | `strip.windCoveragePct >= 95` | PASS | 15/15 sites meet strip.windCoveragePct >= 95 |
| REQ-011 | `strip.roughAreaPct <= 5` | PASS (by design) | the run's allow_rough_pct was 5, within strip.roughAreaPct <= 5 |
| REQ-012 | `strip.floodSoilPct <= 5` | PASS | 15/15 sites meet strip.floodSoilPct <= 5 |
| REQ-003 | `strip.endToEndGradePct <= 1.2` | PASS | 15/15 sites meet strip.endToEndGradePct <= 1.2 |
| REQ-004 | `approach.turbinePenetrations == 0` | PASS | 15/15 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |

![Sites from the agent's pick](agent_best_sites.png)

## 4. Digital thread: requirements to verification

_From `thread_report.md` (2026-12-20 09:16), `traceability.csv` (2026-12-20 09:16), `test_cases.json` (2026-12-20 09:16)._

> Most PASS results confirm the model's numbers really reached the screen, since the screen already filters by them. REQ-003 (end-to-end grade) is the one independent check: it's measured after the screen runs.

_Illustrative requirements and model written for this demo; not Radia data._

#### Summary

12 requirements: 9 OK, 3 need attention (section 7). The screen, run with settings taken from the model, found 15 site(s).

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
| REQ-012 | none |

**Suggested rewrites (LLM; an engineer must approve before changing the requirement):**

- **REQ-008**: The airstrip shall have a drainage capacity of at least [TBD: what must be decided] and be located within [TBD: what must be decided] of existing roads. _(Rewritten to use 'shall' and replace vague terms ('adequate', 'reasonably close') with measurable TBD placeholders. The original 'and' is kept within a single requirement statement to preserve both aspects while maintaining singularity and verifiability.)_
- **REQ-009**: The airstrip surface shall support WindRunner operations with a minimum pavement strength of [TBD: what must be decided] and a load-bearing capacity of [TBD: what must be decided]. _(Rewritten to replace vague term 'suitable' with specific, quantifiable engineering criteria. 'Shall' states the obligation, and TBD placeholders indicate values to be decided rather than invented.)_

#### 2. Model validation (model vs. requirement text vs. code)

- **REQ-003**: model says strip.endToEndGradePct <= 1.2, but the requirement text says: "The elevation difference between the two ends of the airstrip shall not exceed 1.0% of its length."

#### 3. Screen settings derived from the model

| Setting | Value | Set by |
|---|---|---|
| strip_length_m | 1830 | REQ-001 |
| max_slope_pct | 1.5 | REQ-002 |
| allow_rough_pct | 5 | REQ-011 |
| allow_wet_pct | 5 | REQ-012 |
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
| REQ-012 | PASS | 15/15 sites meet strip.floodSoilPct <= 5 |

#### 5. Test cases

22 accepted test case(s), saved in test_cases.json.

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
| REQ-012 | Flood-prone soil | FloodSoilLimit | candidateSite.strip | allow_wet_pct | PASS | 2 | **OK** |

#### 7. What needs attention

- **REQ-003 (Maximum end-to-end grade)**: the model and the requirement text disagree; decide which is right, then fix the other.
- **REQ-008 (Access and drainage)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-009 (Surface)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.

## 5. Surrogate model (machine learning on the screen's runs)

_From `surrogate_report.md` (2026-12-19 22:25), `surrogate_runs.csv` (2026-12-19 22:23), `surrogate_trends.png` (2026-12-19 22:25)._

A machine-learning model trained on runs of the real GIS screen, to predict how many distinct sites it finds for any combination of 5 settings.

#### Key findings

- **Accuracy:** on runs it never saw, the random forest scores R² 0.79 and is off by 4.4 sites on average, against 0.60 for a straight-line model. The miss is similar across sizes: 3.9 sites when the real count is 0-5, 5.7 when it's 16+ (68 such runs to learn from).
- **Max slope per 30 m square (%) matters most, closely followed by Min separation between sites (m):** scrambling it drops R² by 1.99, versus 1.88 for the next setting. Across its range the average predicted site count goes from 5.6 to 29.8.
- **The real-screen check caught a bias:** the surrogate under-predicts at every length (by 3.8 sites on average): from 1,500 to 2,500 m it predicts 26.1 -> 22.8 sites, while the real screen finds 32 -> 23.

#### The dataset

150 runs of the real screen, chosen by a Latin hypercube across these ranges (the site cap was lifted to 100):

| Setting | Range | Default |
|---|---|---|
| Max slope per 30 m square (%) | 0.8 to 2 | 1.5 |
| Min separation between sites (m) | 2000 to 10000 | 5000 |
| Max distance to a turbine (m) | 3000 to 20000 | 10000 |
| Min clearance from a turbine (m) | 500 to 3000 | 1000 |
| Strip length (m) | 1500 to 2500 | 1830 |

Sites found per run: 0 to 92 (median 14.5).

#### Which model predicts best (5-fold cross-validation, on runs each model never saw)

| Model | R² (1 = perfect, 0 = no better than the average) | Average error (sites) |
|---|---|---|
| Baseline (always predicts the average) | -0.06 (± 0.05) | 10.9 |
| Linear regression | 0.60 (± 0.23) | 6.1 |
| Random forest | 0.79 (± 0.04) | 4.4 |

The random forest's miss, split by how many sites the real screen found:

| Real site count | Runs | Average miss (sites) |
|---|---|---|
| 0-5 | 17 | 3.9 |
| 6-15 | 65 | 3.1 |
| 16+ | 68 | 5.7 |

Most runs find few sites, so the model has seen few examples of large counts and is least accurate there. More runs in that region would help.

#### Which settings matter most (permutation importance, random forest)

How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is possible: it means that with this setting scrambled, the predictions are far worse than just guessing the average.

| Rank | Setting | Drop in R² |
|---|---|---|
| 1 | Max slope per 30 m square (%) | 1.99 (± 0.51) |
| 2 | Min separation between sites (m) | 1.88 (± 0.57) |
| 3 | Max distance to a turbine (m) | 0.11 (± 0.03) |
| 4 | Min clearance from a turbine (m) | 0.04 (± 0.02) |
| 5 | Strip length (m) | 0.04 (± 0.01) |

#### How each setting moves the answer (trend curves)

The average predicted site count at the low end, middle, and high end of each range (the numbers behind the chart):

| Setting | Low | Middle | High |
|---|---|---|---|
| Max slope per 30 m square (%) | 5.6 at 0.8 | 20.0 at 1.4 | 29.8 at 2 |
| Min separation between sites (m) | 44.3 at 2000 | 15.8 at 6000 | 11.3 at 10000 |
| Max distance to a turbine (m) | 15.8 at 3000 | 19.5 at 11500 | 21.6 at 20000 |
| Min clearance from a turbine (m) | 23.2 at 500 | 18.4 at 1750 | 17.7 at 3000 |
| Strip length (m) | 21.0 at 1500 | 18.8 at 2000 | 17.6 at 2500 |

![Surrogate trends](surrogate_trends.png)

#### Trade study: what if the strip had to be longer? (REQ-001)

Every other setting at the screen's default. The surrogate predicts; the real screen checks.

| Strip length (m) | Surrogate predicts | Real screen finds | Off by |
|---|---|---|---|
| 1,500 | 26.1 | 32 | -5.9 |
| 1,700 | 24.9 | 31 | -6.1 |
| 1,830 | 24.6 | 32 | -7.4 |
| 2,000 | 24.0 | 27 | -3.0 |
| 2,200 | 23.7 | 26 | -2.3 |
| 2,400 | 22.9 | 25 | -2.1 |
| 2,500 | 22.8 | 23 | -0.2 |

The surrogate under-predicts at every length (by 3.8 sites on average): from 1,500 to 2,500 m it predicts 26.1 -> 22.8 sites, while the real screen finds 32 -> 23.
Good on average is not the same as good at one particular point. A likely reason here: the default slope limit sits where the site count changes fastest with slope, and 150 runs spread over 5 settings leave few runs near this exact combination, so nearby runs with more sites pull the prediction around. The usual fix is to add real runs concentrated around the point you care about (adaptive sampling), and this check is how you find out that you need to.

#### Limits

- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays off when each real run takes hours (CFD, structural analysis), and the same steps apply.
- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating physics, it's guessing.
- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run with the real screen, as the trade study does above.
- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is unavoidable for a smooth model.

## 6. Validation against the real world

_From `validation_report.md` (2026-12-19 22:14), `validation_runways.csv` (2026-12-19 22:14), `validation_heldout.csv` (2026-12-19 22:14), `validation_picks.csv` (2026-12-19 22:14)._

#### Check 1: does the screen accept real runways?

Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own rules: would it fit a strip of the same length and direction within 150 m of it?

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 3/35 (9%) | 9/35 (26%) |
| Unpaved (turf, dirt, gravel), all rules | 1/13 (8%) | 4/13 (31%) |
| Paved, all rules | 2/22 (9%) | 5/22 (23%) |
| All runways, terrain only (land cover ignored) | 4/35 (11%) | 22/35 (63%) |
| Only runways that meet the rule on bare-earth data, terrain only | 3/8 (38%) | 8/8 (100%) |

Paved runways are mapped as built-up, and the screen is right to keep new strips off built land, so the terrain-only row is the fairest test of the flatness rule.

#### Check 1 again, on held-out runways

The fix above was chosen by looking at the Colorado runways, so its score there is a little optimistic. These runways, on the same high plains in western Kansas and Nebraska, played no part in choosing it. Nothing was changed after seeing them.

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 8/65 (12%) | 19/65 (29%) |
| Unpaved (turf, dirt, gravel), all rules | 6/24 (25%) | 10/24 (42%) |
| Paved, all rules | 1/40 (2%) | 8/40 (20%) |
| All runways, terrain only (land cover ignored) | 14/65 (22%) | 45/65 (69%) |
| Only runways that meet the rule on bare-earth data, terrain only | 13/25 (52%) | 24/25 (96%) |

Measured with 3DEP bare earth (65 with data), the typical held-out runway has a median square of 0.91% and roughest 5% of 1.92%, against 1.02% and 2.01% for the Colorado yardstick.

#### Check 2: are the screen's picks really flat?

Every pick is measured again with USGS 3DEP bare-earth elevation (10 m, averaged to 30 m). The yardstick is the typical real runway, measured the same way (35 runways with data): median square 1.02%, roughest 5% of squares 2.01%, end to end 0.51%. A pick passes if its typical and roughest squares are no worse than that.

| Rule | Sites picked | As flat as a real runway | Roughest 5% of squares, worst pick % |
|---|---|---|---|
| Before (every square <= 1.5%) | 4 | 4/4 (100%) | 1.18 |
| After (smoothed, 5% may be rough) | 15 | 12/15 (80%) | 2.97 |

Every pick under the new rule:

| Rank | Screen's end-to-end % | 3DEP median square % | 3DEP roughest 5% % | 3DEP end-to-end % | As flat as a real runway |
|---|---|---|---|---|---|
| 1 | 0.19 | 0.54 | 1.01 | 0.16 | yes |
| 2 | 0.265 | 0.51 | 1.07 | 0.31 | yes |
| 3 | 0.257 | 0.68 | 1.31 | 0.27 | yes |
| 4 | 0.422 | 0.94 | 2.31 | 0.56 | **no** |
| 5 | 0.382 | 0.58 | 1.17 | 0.4 | yes |
| 6 | 0.212 | 0.72 | 1.32 | 0.22 | yes |
| 7 | 0.292 | 0.64 | 1.05 | 0.38 | yes |
| 8 | 0.055 | 1.43 | 2.97 | 0.13 | **no** |
| 9 | 0.452 | 0.6 | 0.98 | 0.47 | yes |
| 10 | 0.454 | 0.56 | 1.11 | 0.54 | yes |
| 11 | 0.537 | 0.7 | 1.18 | 0.36 | yes |
| 12 | 0.602 | 0.74 | 1.04 | 0.63 | yes |
| 13 | 0.387 | 0.7 | 1.4 | 0.45 | yes |
| 14 | 0.143 | 0.88 | 2.22 | 0.12 | **no** |
| 15 | 0.508 | 0.83 | 1.55 | 0.5 | yes |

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

#### Every held-out runway tested

| Airport | Runway | Surface | Length m | Before | After | 3DEP median square % | Why rejected (after) |
|---|---|---|---|---|---|---|---|
| 27KS Bellamy Farm Airport | 13/31 | TURF | 914 | no | no | 1.9 | too steep (59% of squares over 1.5%, steepest 3.13%) |
| 38V Arthur Municipal Airport | 06/24 | TURF-F | 811 | no | no | 1.01 | too steep (56% of squares over 1.5%, steepest 3.62%) |
| 3KS9 Tri Rotor Airport | 17/35 | ASP | 1158 | no | no | 1.12 | too steep (39% of squares over 1.5%, steepest 3.93%); land cover (46% built-up) |
| 46NE Jantzen Airport | 18/36 | TURF | 640 | no | no | 2.39 | too steep (81% of squares over 1.5%, steepest 4.9%); land cover (12% built-up) |
| 46NE Jantzen Airport | 9/27 | TURF | 853 | no | no | 0.91 | too steep (31% of squares over 1.5%, steepest 6.33%) |
| 4NE0 Regier Brothers Airport | 09/27 | TURF | 792 | no | no | 1.44 | too steep (42% of squares over 1.5%, steepest 2.48%); land cover (3% built-up) |
| 6KS4 Bussen Airport | 14/32 | TURF | 915 | no | no | 1.34 | too steep (9% of squares over 1.5%, steepest 1.71%); land cover (13% built-up) |
| 7NE5 Lierley Farms Airport | 18/36 | TURF | 1219 | no | no | 3.9 | too steep (93% of squares over 1.5%, steepest 6.94%) |
| 82NE DRC Airport | 12/30 | Turf | 1386 | no | no | 1.18 | too steep (20% of squares over 1.5%, steepest 2.3%) |
| K1V2 Grant County Airport | 17/35 | ASPH-G | 1212 | no | no | 0.99 | too steep (30% of squares over 1.5%, steepest 6.66%); land cover (31% built-up) |
| K2K3 Stanton County Municipal Airport | 08/26 | ASPH-F | 576 | no | no | 0.28 | too steep (5% of squares over 1.5%, steepest 2.75%); land cover (40% built-up) |
| K2K3 Stanton County Municipal Airport | 17/35 | CONC-G | 1585 | no | no | 1.2 | too steep (19% of squares over 1.5%, steepest 2.91%); land cover (46% built-up) |
| K36K Kearny County Airport | 02/20 | GRS | 786 | no | no | 1.56 | too steep (34% of squares over 1.5%, steepest 3.71%); land cover (5% built-up) |
| K36K Kearny County Airport | 14/32 | ASPH-G | 1036 | no | no | 0.88 | too steep (34% of squares over 1.5%, steepest 2.98%); land cover (40% built-up) |
| K3K3 Syracuse Hamilton County Municipal Airport | 13/31 | ASPH-G | 914 | no | no | 0.89 | land cover (18% built-up) |
| K3K3 Syracuse Hamilton County Municipal Airport | 18/36 | CONC-G | 1402 | no | no | 1.45 | too steep (30% of squares over 1.5%, steepest 11.02%); land cover (19% built-up) |
| K3K7 Mark Hoard Memorial Airport | 08/26 | ASP | 659 | no | no | 0.58 | too steep (17% of squares over 1.5%, steepest 2.18%); land cover (9% built-up) |
| K42V Jones Airport | 15/33 | CON | 1067 | no | no | 3.45 | too steep (97% of squares over 1.5%, steepest 5.28%); land cover (1% built-up) |
| K9V5 Modisett Airport | 14/32 | CON | 1189 | no | no | 1.09 | too steep (5% of squares over 1.5%, steepest 1.73%); land cover (45% built-up) |
| KADT Atwood-Rawlins City-County Airport | 04/22 | GRS | 732 | no | no | 1.9 | too steep (64% of squares over 1.5%, steepest 3.47%); land cover (6% built-up) |
| KADT Atwood-Rawlins City-County Airport | 17/35 | ASP | 1524 | no | no | 1.5 | too steep (44% of squares over 1.5%, steepest 1.92%); land cover (12% built-up) |
| KAIA Alliance Municipal Airport | 08/26 | ASP | 1887 | no | no | 0.65 | land cover (75% built-up) |
| KAIA Alliance Municipal Airport | 12/30 | ASP | 2805 | no | no | 0.89 | land cover (81% built-up) |
| KBFF Western Neb. Rgnl/William B. Heilig Airport | 05/23 | ASP | 2439 | no | no | 0.64 | land cover (67% built-up) |
| KBFF Western Neb. Rgnl/William B. Heilig Airport | 12/30 | ASP | 2523 | no | no | 0.64 | land cover (76% built-up) |
| KCDR Chadron Municipal Airport | 03/21 | CON | 1828 | no | no | 1.87 | too steep (13% of squares over 1.5%, steepest 4.22%); land cover (70% built-up) |
| KCDR Chadron Municipal Airport | 12/30 | CON | 1341 | no | no | 1.44 | too steep (6% of squares over 1.5%, steepest 4.85%); land cover (58% built-up) |
| KCNP Billy G Ray Field | 12/30 | ASP | 1219 | no | no | 1.3 | too steep (10% of squares over 1.5%, steepest 2.62%); land cover (31% built-up) |
| KEHA Elkhart Morton County Airport | 04/22 | ASP | 1494 | no | no | 1.44 | too steep (7% of squares over 1.5%, steepest 1.78%); land cover (45% built-up) |
| KEHA Elkhart Morton County Airport | 17/35 | ASP | 1496 | no | no | 0.91 | too steep (10% of squares over 1.5%, steepest 2.07%); land cover (43% built-up) |
| KGLD Goodland Municipal Airport | 05/23 | ASP | 1220 | no | no | 0.8 | land cover (44% built-up) |
| KGLD Goodland Municipal Airport | 12/30 | CON | 1676 | no | no | 1.3 | land cover (55% built-up) |
| KGRN Gordon Municipal Airport | 04/22 | ASP | 1584 | no | no | 1.26 | too steep (10% of squares over 1.5%, steepest 1.96%); land cover (32% built-up) |
| KGRN Gordon Municipal Airport | 11/29 | ASP | 696 | no | no | 0.58 | land cover (37% built-up) |
| KHQG Hugoton Municipal Airport | 02/20 | CON | 1524 | no | no | 0.35 | land cover (43% built-up) |
| KHQG Hugoton Municipal Airport | 13/31 | ASP | 926 | no | no | 0.54 | land cover (31% built-up) |
| KIBM Kimball Municipal Robert E Arraj Field | 10/28 | CON | 1889 | no | no | 1.06 | too steep (23% of squares over 1.5%, steepest 2.82%); land cover (37% built-up) |
| KIML Imperial Municipal Airport | 03/21 | GRE | 840 | no | no | 0.71 | land cover (5% built-up) |
| KIML Imperial Municipal Airport | 13/31 | CON | 1531 | no | no | 0.65 | too steep (21% of squares over 1.5%, steepest 3.13%); land cover (56% built-up) |
| KOGA Ogallala Municipal Airport Searle Field | 13/31 | ASP | 1128 | no | no | 1.35 | too steep (26% of squares over 1.5%, steepest 2.6%); land cover (51% built-up) |
| KSNY Sidney Municipal Airport Lloyd W Carr Field | 03/21 | TURF-G | 1434 | no | no | 1.18 | too steep (14% of squares over 1.5%, steepest 2.73%); land cover (5% built-up) |
| KSNY Sidney Municipal Airport Lloyd W Carr Field | 13/31 | CONC-G | 2012 | no | no | 1.58 | land cover (50% built-up) |
| KSYF Cheyenne County Municipal Airport | 14/32 | CON | 1585 | no | no | 1.54 | too steep (60% of squares over 1.5%, steepest 4.49%); land cover (39% built-up) |
| KSYF Cheyenne County Municipal Airport | 18/36 | GRS | 705 | no | no | 1.74 | too steep (70% of squares over 1.5%, steepest 3.12%) |
| KULS Ulysses Airport | 17/35 | CON | 1829 | no | no | 1.48 | land cover (50% built-up) |
| US-6883 Rothwell Airport | 08/26 | Turf | 648 | no | no | 0.52 | too steep (20% of squares over 1.5%, steepest 4.28%) |
| 00IG Goltl Airport | 18/36 | nan | 747 | yes | yes | 0.32 | - |
| 3KS4 Eveleigh Farms Airport | N/S | TURF | 1128 | no | yes | 0.96 | - |
| 4V6 Hay Springs Municipal Airport | 11/29 | TURF-G | 846 | yes | yes | 0.79 | - |
| 5K0 Bressler Field | 08/26 | TURF-G | 1055 | no | yes | 0.54 | - |
| 5K0 Bressler Field | 17/35 | TURF-G | 692 | yes | yes | 0.52 | - |
| 5K2 Tribune Municipal Airport | 17/35 | CONC-E | 1526 | no | yes | 0.64 | - |
| 8KS0 Morgan Farms Airport | 08/26 | TURF | 853 | no | yes | 0.67 | - |
| K3K7 Mark Hoard Memorial Airport | 17/35 | ASP | 1554 | yes | yes | 0.36 | - |
| KAIA Alliance Municipal Airport | 17/35 | ASP | 1924 | no | yes | 0.61 | - |
| KCBK Shalz Field | 04/22 | GRS | 792 | no | yes | 0.82 | - |
| KCBK Shalz Field | 12/30 | GRS | 811 | yes | yes | 0.98 | - |
| KCBK Shalz Field | 17/35 | CON | 1558 | no | yes | 0.86 | - |
| KGGF Grant Municipal Airport | 15/33 | CON | 1462 | no | yes | 0.0 | - |
| KGLD Goodland Municipal Airport | 17/35 | GRS | 535 | yes | yes | 0.43 | - |
| KOGA Ogallala Municipal Airport Searle Field | 08/26 | CON | 1555 | no | yes | 0.79 | - |
| KOKS Garden County Airport/King Rhiley Field | 12/30 | CON | 1432 | no | yes | 0.59 | - |
| KULS Ulysses Airport | 12/30 | CON | 1402 | no | yes | 0.98 | - |
| SN55 R J C Farms Inc Airport | 17/35 | TURF | 671 | yes | yes | 0.33 | - |
| US-6883 Rothwell Airport | 13/31 | Turf/Dirt | 611 | yes | yes | 0.36 | - |

#### Left out (0): end coordinates disagree with the listed length

None.

## 7. Evals and decisions

_From `eval_results.json` (2026-11-29 16:17)._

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
| text only, L1+L2 (Nov 29) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.12 (0-1) | 0/8 |
| claims first, L1+L2 (Nov 29) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.5 (0-2) | 0/8 |
| text only, L1+L2 (Nov 29) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.12 (0-1) | 0/8 |
| claims first, L1+L2 (Nov 29) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.25 (0-2) | 0/8 |
| before lessons (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.0 (0-0) | 0/6 |
| after lessons L1+L2 (frozen data) (re-scored) | nemotron-3.5-lightning-30b-a3b | frozen snapshot | 0.83 (0-3) | 0/6 |
| model: nemotron-3-ultra-550b (frozen data) (re-scored) | nemotron-3-ultra-550b-a55b | frozen snapshot | 1.0 (0-3) | 0/4 |
| before lessons (re-scored) | nemotron-3.5-lightning-30b-a3b | latest screen run | 1.0 (0-3) | 0/5 |

**Recent decisions** (newest first; every one is in `change_log.jsonl`):

- 2026-12-20 10:33, fix, by Claude: The checks now also catch the wrong verdict for one site ("rank 7 has a rough ground flag" when its ground is flat). On 85 saved texts with 555 such verdicts it raised one flag, and that was a real mistake nobody had noticed. The number check now accepts a round number that says it is rounded ("over 9,500 m" for 9,588 m).
- 2026-12-20 09:47, fix, by Claude: The checks now catch two LLM mistakes they used to miss: a count that does not match ("six sites", then three ranks) and a false claim about every site ("all sites passed the dry soil check"). On 76 saved reports and answers they flag exactly those two real mistakes and nothing new. The agent eval now also fails an answer with a wrong comparison, so its scores are stricter than before.
- 2026-12-20 09:43, eval, by engineer: ask agent: 6/9 questions answered right; model nvidia/nemotron-3.5-lightning-30b-a3b
- 2026-12-20 09:19, decision, by engineer: New requirement REQ-012: no more than 5% of the strip on soil that USDA rates as flooding occasionally or more often. The screen already used this limit; now the system model sets it and the digital thread measures it on every site. REQ-008 keeps its vague drainage wording, since flooding is only part of drainage. Also fixed: rounding let a strip go one 30 m square over the limit (Limon and Sweetwater sites unchanged).
- 2026-12-19 22:30, decision, by Claude: The screen now searches for dry ground: at most 5% of a strip may be on soil that floods (USDA 2020 map). Limon goes from 7 to 10 of 15 sites that are flat and dry; the Iowa area goes from 7 wet sites to none. soil.py still checks every pick with the live survey, which also knows about ponding.
- 2026-12-19 22:30, eval, by engineer: ask agent: 8/9 questions answered right; model nvidia/nemotron-3.5-lightning-30b-a3b
- 2026-12-19 21:45, decision, by Claude: The flatness rule stays the same everywhere. Tested on 40 real runways each in Iowa (18 accepted) and west Texas (20 of 39): counting only runways that meet the rule on bare-earth data, the screen accepts 44 of 45 over all four regions, so the low scores come from steep runways, not a rule that is too strict.
- 2026-12-19 21:34, fix, by Claude: Soil check: ponding is counted like flooding (at least 5% of years). It used to count rare ponding too, which flagged 10 of 15 Texas sites instead of 4. Limon results unchanged.

## Caveats across the project

- **A screening tool, not engineering.** 30 m elevation data, a simplified approach surface, a soil map
  that shows flooding but not strength, and no land ownership data. Every site needs a proper survey.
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
