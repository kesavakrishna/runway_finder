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
| 1 | 1.5 | 5000 | 5000 | 1000 | 15 | 0.762 | Trial 0 yielded 15 sites with all mean slopes under 1.0% and end-to-end grades under 1.0%, but the median turbine distance was 4502 m and three of the top sites were over 9000 m from turbines. Reducing max_dist_to_turbine_m will test whether closer sites can be found while still meeting the ≥6 site requirement. |
| 2 | 1.5 | 5000 | 3000 | 1000 | 15 | 0.848 | Trial 1 reduced max_dist_to_turbine_m to 5000 m, improving median turbine distance to 2563 m and bringing the top three sites within ~4500 m, while all 15 sites still met the <1.0% slope and grade criteria. To test whether even closer sites are viable while maintaining the ≥6 site requirement, the next trial will lower max_dist_to_turbine_m to the minimum allowed 3000 m. |
| 3 | 1.5 | 3000 | 3000 | 1000 | 15 | 0.762 | Trial 2 pushed max_dist_to_turbine_m to its minimum 3000 m, yielding 15 sites with median turbine distance 1733 m and worst mean slope 0.848 % (still under 1.0 %). To test whether reducing the minimum separation distance between sites can increase site count or improve turbine proximity without violating slope/grade limits, the next trial will lower min_separation_m to 3000 m while keeping max_dist_to_turbine_m at 3000 m. |
| 4 | 1.5 | 2000 | 3000 | 1000 | 15 | 0.739 | Trial 3 achieved 15 sites with all mean slopes and end-to-end grades well under 1.0%, median turbine distance 1758 m, and top sites as close as 1006 m. To test whether further reducing the minimum separation between reported sites can improve turbine proximity or site count while still meeting the ≥6 site requirement and the <1.0% slope/grade limits, the next trial will lower `min_separation_m` to its minimum allowed value of 2000 m while keeping the tight turbine distance constraint at 3000 m. |
| 5 | 1.5 | 2000 | 3000 | 1500 | 15 | 0.802 | Trial 4 established that with min_turbine_clearance_m at 1000 we get 15 sites, median turbine distance ~1698 m, and all slope/grade stats well under 1.0%. Raising min_turbine_clearance_m to 1500 tests the trade-off between enforcing greater turbine clearance and maintaining ≥6 viable sites while keeping other constraints tight. |

**Agent's pick:** trial 4. Trial 4 meets all constraints with 15 sites, worst-mean slope 0.739% and worst-end-to-end grade 0.681%, both well under 1.0%. Its median turbine distance of 1698 m is the closest of any trial, and top sites reach as near as 1006 m, satisfying the preference for sites closer to turbines while keeping all slope/grade limits compliant.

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
| REQ-013 | `approach.obstaclePenetrations == 0` | PASS | 15/15 sites meet approach.obstaclePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |
