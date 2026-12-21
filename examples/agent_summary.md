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
| 0 | 1.5 | 5000 | 10000 | 1000 | 15 | 0.662 | baseline: default settings |
| 1 | 1.5 | 5000 | 5000 | 1000 | 15 | 0.762 | Reduce max_dist_to_turbine_m to 5000m to test how many sites remain while preferring closer turbines, keeping other settings as in Trial 0. |
| 2 | 1.5 | 5000 | 3000 | 1000 | 15 | 0.848 | Reduce max_dist_to_turbine_m to 3000m (minimum allowed) to strongly prefer sites closer to turbines, testing how site count and slope metrics are affected while keeping other settings as Trial 1. |
| 3 | 1.0 | 5000 | 3000 | 1000 | 2 | 0.619 | Tighten the per-pixel slope limit to 1.0% to ensure all selected sites have average slope comfortably under the 1.0% goal while maintaining close turbine proximity observed in Trial 2. |
| 4 | 1.2 | 5000 | 3000 | 1000 | 6 | 0.721 | Test if a moderate slope limit of 1.2% recovers more sites while maintaining the goal of average slope under 1.0%, building on the close-turbine proximity from Trial 3. |
| 5 | 1.2 | 4000 | 3000 | 1000 | 8 | 0.721 | Reduce min_separation_m from 5000m to 4000m to test if allowing sites to be closer together increases the number of distinct candidate sites above 6 while maintaining the average slope under 1.0% and end-to-end grade under 1.0% constraints and the close turbine proximity (max_dist_to_turbine_m: 3000m) established in Trial 4. |
| 6 | 1.2 | 3000 | 3000 | 1000 | 11 | 0.78 | Test if reducing min_separation_m from 4000m to 3000m increases the number of distinct candidate sites beyond 8 while maintaining the average slope under 1.0% and end-to-end grade under 1.0% constraints and close turbine proximity (max_dist_to_turbine_m: 3000m), helping identify the separation threshold for site count. |

**Agent's pick:** trial 6. Trial 6 yields 11 distinct candidate sites, well above the minimum of 6, with worst-mean slope 0.78% and worst-end-to-end grade 0.663%, both under the 1.0% threshold. Its median nearest turbine distance of 1758 m is the closest among all valid trials, strongly preferring closer turbine proximity while satisfying slope and grade constraints.

**Requirements check of the pick** (by the digital thread, against `windrunner_ground_ops.sysml`): no modeled requirement fails.

| Requirement | Rule | Result | Detail |
|---|---|---|---|
| REQ-001 | `strip.lengthM >= 1830` | PASS | 11/11 sites meet strip.lengthM >= 1830 |
| REQ-002 | `strip.maxPointGradePct <= 1.5` | PASS (by design) | the run's max_slope_pct was 1.2, within strip.maxPointGradePct <= 1.5 |
| REQ-010 | `strip.windCoveragePct >= 95` | PASS | 11/11 sites meet strip.windCoveragePct >= 95 |
| REQ-011 | `strip.roughAreaPct <= 5` | PASS (by design) | the run's allow_rough_pct was 5, within strip.roughAreaPct <= 5 |
| REQ-012 | `strip.floodSoilPct <= 5` | PASS | 11/11 sites meet strip.floodSoilPct <= 5 |
| REQ-003 | `strip.endToEndGradePct <= 1.2` | PASS | 11/11 sites meet strip.endToEndGradePct <= 1.2 |
| REQ-004 | `approach.turbinePenetrations == 0` | PASS | 11/11 sites meet approach.turbinePenetrations == 0 |
| REQ-013 | `approach.obstaclePenetrations == 0` | PASS | 11/11 sites meet approach.obstaclePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 11/11 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 11/11 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |
