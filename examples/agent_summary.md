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
| 0 | 1.5 | 5000 | 10000 | 1000 | 15 | 0.619 | baseline: default settings |
| 1 | 1.5 | 5000 | 5000 | 1000 | 15 | 0.723 | Reducing max_dist_to_turbine_m from 10000 to 5000 tests the effect of restricting candidate sites to within 5 km of wind farms, which should increase turbine proximity while preserving the slope and separation constraints already configured. |
| 2 | 1.5 | 5000 | 6000 | 1000 | 15 | 0.705 | Testing an intermediate max_dist_to_turbine_m of 6000m to balance turbine proximity against the excessive blocked approaches observed at 5km, while keeping other constraints unchanged to isolate the distance effect. |
| 3 | 1.5 | 5000 | 5500 | 1000 | 15 | 0.705 | With slope and grade constraints already met across all 15 sites (worst mean slope 0.705%, worst end-to-end grade 0.602%), the next optimization focus is tightening the turbine proximity threshold. Testing max_dist_to_turbine_m = 5500m interpolates between the 5km and 6km settings to identify the distance threshold that maximizes site availability while minimizing blocked approaches and maximizing turbine proximity. |
| 4 | 1.5 | 5000 | 4500 | 1000 | 15 | 0.729 | Testing max_dist_to_turbine_m = 4500m probes the lower bound of turbine proximity while keeping slope, separation, and clearance constraints fixed. This will reveal how close sites can be to turbines before blocked approaches increase sharply or other constraints bind, given that all 15 current sites already satisfy <1.0% mean slope and end-to-end grade. |
| 5 | 1.5 | 5000 | 4000 | 1000 | 15 | 0.762 | With mean slope and end-to-end grade already well under 1.0% across all 15 sites in every trial, the remaining optimization axis is turbine proximity. Testing max_dist_to_turbine_m = 4000m continues the downward trend from 4.5km to evaluate how close sites can get to turbines while preserving the site count and revealing the blocked-approach scaling point. |
| 6 | 1.5 | 5000 | 3500 | 1000 | 15 | 0.795 | Probing a lower turbine distance bound at 3500m continues the established trend of increasing turbine proximity while monitoring whether the 15-site count, <1.0% mean slope, and <1.0% end-to-end grade constraints hold. This identifies the proximity floor before other constraints begin to bind. |

**Agent's pick:** trial 6. Trial 6 achieves the closest turbine proximity with a median nearest turbine distance of 2010 m and the third-ranked site at 1465 m, while all 15 sites maintain mean slope under 0.8 % and end-to-end grade under 0.65 %, comfortably satisfying the <1.0 % constraints. All trials meet the site count and slope limit requirements, but T6 optimizes for the preferred closer turbine distances without violating any constraints.

**Requirements check of the pick** (by the digital thread, against `windrunner_ground_ops.sysml`): no modeled requirement fails.

| Requirement | Rule | Result | Detail |
|---|---|---|---|
| REQ-001 | `strip.lengthM >= 1830` | PASS | 15/15 sites meet strip.lengthM >= 1830 |
| REQ-002 | `strip.maxPointGradePct <= 1.5` | PASS (by design) | the run's max_slope_pct was 1.5, within strip.maxPointGradePct <= 1.5 |
| REQ-011 | `strip.roughAreaPct <= 5` | PASS (by design) | the run's allow_rough_pct was 5, within strip.roughAreaPct <= 5 |
| REQ-003 | `strip.endToEndGradePct <= 1.2` | PASS | 15/15 sites meet strip.endToEndGradePct <= 1.2 |
| REQ-004 | `approach.turbinePenetrations == 0` | PASS | 15/15 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |
