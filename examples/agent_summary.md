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
