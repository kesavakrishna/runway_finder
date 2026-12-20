# Agent tuning summary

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
