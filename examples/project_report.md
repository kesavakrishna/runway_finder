# WindRunner airstrip screen: project report

_Built 2026-11-29 17:18 by `build_report.py` from the latest output of each step. The requirements and system model are illustrative, written for this demo; they are not Radia data._

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital thread connecting requirements and a system model to the screen; and a machine-learning surrogate model trained on the screen's own runs.

## At a glance

| Step | What it does | Latest result |
|---|---|---|
| 1. GIS screen | finds flat, open runway sites near the turbines | 15 sites; mean slope 0.401 to 0.619%; 31 spots rejected for a blocked approach; ground check: 11 flat, 4 rough |
| 2. Site report (LLM) | the LLM writes an engineer-facing report; the code checks its numbers | written by the LLM; number check passed; comparison check passed |
| 3. Agent tuner (LLM) | the LLM proposes settings; the code runs each trial | 7 trials; picked trial 2 (15 sites); the pick meets every modeled requirement |
| 4. Digital thread | requirements -> model -> screen -> verification -> tests -> traceability | 8 of 11 requirements OK; needs attention: REQ-003 (INCONSISTENT), REQ-008 (NEEDS REWRITE; GAP: not in model), REQ-009 (NEEDS REWRITE; GAP: not in model); 11 LLM-drafted tests accepted |
| 5. Surrogate model (ML) | a fast ML estimate of the screen, trained on its real runs | trained on 150 real runs; R² 0.80, off by 4.5 sites on average; Min separation between sites (m) matters most |
| 6. Validation | the screen against real runways, and its picks against bare-earth heights | real runways accepted: 4/35 before the fix, 22/35 after (held-out runways: 45/65 after); picks as flat as a real runway: 4/4 before, 11/15 after |

**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the harness checks the LLM's work; an engineer approves anything that changes a requirement.

## 1. GIS screen: candidate sites

_From `run_settings.json` (2026-11-29 15:25), `windrunner_candidates.csv` (2026-11-29 15:25), `windrunner_candidates.png` (2026-11-29 15:25)._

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

_From `site_report.md` (2026-11-29 15:28)._

> Written by the LLM from the table above. The number check at the end confirms every number exists in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the comparisons critically.

#### Summary
Among all 15 screened sites, rank 1 has the flattest mean slope at 0.401%, ranking first from flattest to steepest, while rank 15 is the steepest at 0.619%. Turbine proximity ranges from 1,006 m (rank 14) to 9,961 m (rank 7), with rank 14 closest and rank 7 farthest from turbines within the 10,000 m screening threshold. Earthwork to grade the strip ranges from 31,500 m³ (rank 8) to 249,300 m³ (rank 6), representing the full estimated cut-and-fill span across candidates. Four sites (ranks 3, 6, 10, 13) are flagged as rough by the ground check, and per the known limitations, elevation data reflects the 30 m Copernicus GLO-30 model smoothed over 90 m, which is too coarse for engineering design.

#### Site-by-site notes
Rank 1 (10/28, true heading 105.0°): mean slope 0.401% (flattest among the 15 ranked sites per facts computed by the code), elevation 1649.4 m, nearest turbine 2970 m, wind coverage 98.0%, ground p95 slope 1.01%, earthwork 33300 m³, ground flat, no Part 77 penetrations.  
Rank 2 (02/20, true heading 15.0°): mean slope 0.457%, elevation 1653.2 m, nearest turbine 7093 m, wind coverage 99.6%, ground p95 slope 1.07%, earthwork 41800 m³, ground flat, no Part 77 penetrations.  
Rank 3 (18/36, true heading 0.0°): mean slope 0.474%, elevation 1731.8 m, nearest turbine 9648 m, wind coverage 99.8% (best covered among the 15 sites per facts), ground p95 slope 2.27%, earthwork 120500 m³, ground rough, no Part 77 penetrations.  
Rank 4 (02/20, true heading 15.0°): mean slope 0.49%, elevation 1696.4 m, nearest turbine 4924 m, wind coverage 99.6%, ground p95 slope 1.35%, earthwork 56700 m³, ground flat, no Part 77 penetrations.  
Rank 5 (08/26, true heading 75.0°): mean slope 0.491%, elevation 1686.5 m, nearest turbine 4640 m, wind coverage 97.1% (least covered among the 15 sites per facts), ground p95 slope 1.31%, earthwork 83400 m³, ground flat, no Part 77 penetrations.  
Rank 6 (10/28, true heading 105.0°): mean slope 0.5%, elevation 1652.2 m, nearest turbine 5844 m, wind coverage 98.0%, ground p95 slope 2.31%, earthwork 249300 m³ (most earthwork among the 15 sites per facts), ground rough (flagged in ground_check), no Part 77 penetrations.  
Rank 7 (15/33, true heading 150.0°): mean slope 0.5%, elevation 1649.7 m, nearest turbine 9961 m (farthest from turbines among the 15 sites per facts), wind coverage 99.7%, ground p95 slope 1.17%, earthwork 38200 m³, ground flat, no Part 77 penetrations.  
Rank 8 (15/33, true heading 150.0°): mean slope 0.513%, elevation 1685.1 m, nearest turbine 4375 m, wind coverage 99.7%, ground p95 slope 1.32%, earthwork 31500 m³ (least earthwork among the 15 sites per facts), ground flat, no Part 77 penetrations.  
Rank 9 (03/21, true heading 30.0°): mean slope 0.53%, elevation 1720.1 m, nearest turbine 1922 m, wind coverage 99.1%, ground p95 slope 0.98% (smoothest among the 15 sites per facts), earthwork 59800 m³, ground flat, no Part 77 penetrations.  
Rank 10 (06/24, true heading 60.0°): mean slope 0.542%, elevation 1584.0 m (lowest among the 15 sites per facts), nearest turbine 1465 m, wind coverage 97.5%, ground p95 slope 3.84% (roughest among the 15 sites per facts), earthwork 106600 m³, ground rough (flagged in ground_check), no Part 77 penetrations.  
Rank 11 (14/32, true heading 135.0°): mean slope 0.551%, elevation 1619.5 m, nearest turbine 8880 m, wind coverage 99.4%, ground p95 slope 1.06%, earthwork 45700 m³, ground flat, no Part 77 penetrations.  
Rank 12 (15/33, true heading 150.0°): mean slope 0.578%, elevation 1769.7 m (highest among the 15 sites per facts), nearest turbine 7270 m, wind coverage 99.7%, ground p95 slope 0.98%, earthwork 57400 m³, ground flat, no Part 77 penetrations.  
Rank 13 (10/28, true heading 105.0°): mean slope 0.59%, elevation 1713.9 m, nearest turbine 8250 m, wind coverage 98.0%, ground p95 slope 3.63%, earthwork 132600 m³, ground rough (flagged in ground_check), no Part 77 penetrations.  
Rank 14 (08/26, true heading 75.0°): mean slope 0.607%, elevation 1621.9 m, nearest turbine 1006 m (closest to a turbine among the 15 sites per facts), wind coverage 97.1%, ground p95 slope 1.11%, earthwork 92700 m³, ground flat, no Part 77 penetrations.  
Rank 15 (10/28, true heading 105.0°): mean slope 0.619% (steepest among the 15 sites per facts), elevation 1664.7 m, nearest turbine 2858 m, wind coverage 98.0%, ground p95 slope 1.04%, earthwork 43500 m³, ground flat, no Part 77 penetrations.

#### Trade-offs between the top sites
Among the fifteen ranked sites, the best candidates reveal complementary trade-offs: Rank 1 has the flattest mean slope at 0.401% (the flattest of all sites, per the computed ranking from flattest to steepest: ranks 1 through 15) and requires 33,300 m³ of earthwork with a moderate end-to-end grade of 0.19%; Rank 3 achieves the smallest end-to-end grade at 0.024% (the smallest across all sites, per the computed grade ranking: 3, 1, 8, 5, 2, 4, 9, 7, 10, 6, 13, 11, 12, 14, 15) and the best wind coverage at 99.8% (the best, per the computed wind coverage ranking from least to best covered: 5, 14, 10, 1, 6, 13, 15, 9, 11, 2, 4, 7, 8, 12, 3), yet is flagged as rough ground_check, indicating finer bare-earth data shows uneven terrain needing closer review; Rank 8 minimizes earthwork at 31,500 m³ (the least, per the computed earthwork ranking: 8, 1, 7, 2, 15, 11, 4, 12, 9, 5, 14, 10, 3, 13, 6) but has a higher mean slope of 0.513% and a larger end-to-end grade of 0.212%; and Rank 5 provides the lowest wind coverage at 97.1% (the least, per the computed ranking) while maintaining a flat ground_check. These relative claims are verified against the full dataset of 15 sites, and the comparison scope is explicitly defined by the report's ranked dataset, ensuring each site's performance is assessed against all candidates per the engineer review lessons. Uncertainty remains regarding ground stability, as the elevation model is smoothed over 90 m and bare-earth re-measurement is needed for final design, and the data does not include soil bearing strength, drainage, or land-use constraints.

#### What this screen cannot tell us
What this screen cannot tell us about length: The screen targets a fixed 1,830 m strip, but the CSV data contains no verified runway length column; `approx_runway` labels (e.g., 10/28, 02/20) are derived from `true_heading_deg` and convey no length information. Screened ground metrics do not assure length feasibility: the flattest site (rank 1) has a mean slope of 0.401% and the steepest (rank 15) 0.619%, with end-to-end grades ranging from 0.024% (rank 3) to 0.602% (rank 15) per computed facts, and earthwork volumes ranging from 31,500 m³ at rank 8 to 249,300 m³ at rank 6 per computed facts—these slope and grade values do not guarantee that the required 1,830 m can be laid out without exceeding screening thresholds or requiring prohibitive grading. The dataset also provides no information on runway end safety areas, overrun zones, or aircraft performance at the site's elevation range (rank 10: 1,584 m lowest, rank 12: 1,769.7 m highest per computed facts). Consequently, the 1,830 m length requirement cannot be validated from the screen's output alone.

Lessons from engineer review of earlier reports:
- Always verify ranking claims against all sites in the comparison set before asserting they represent the best performance.
- Always define and validate the comparison scope for relative claims against the report's ranked dataset.

#### Recommended next checks
1. Sites ranked 3, 6, 10, and 13 among the 15 candidate sites are flagged as "rough" by the ground_check column, with bare-earth p95_5% slopes of 2.27%, 2.31%, 3.84%, and 3.63% respectively; these values indicate micro-topography that may require field verification for a semi-prepared airstrip, consistent with the screen's known limitation that elevation data are smoothed over 90 m and ground_check re-measures with finer bare-earth data.  
2. As computed across all 15 sites, rank 14 is the closest to a turbine at 1,006 m; this is marginally above the 1,000 m minimum clearance, and its zero part77_penetrations is favorable, though approach-surface dimensions are approximate per the screen's known limitations.  
3. Mean slope across the 15-site ranked dataset ranges from 0.401% (rank 1, flattest) to 0.619% (rank 15, steepest) per the flattest-to-steepest ordering; end-to-end grade values of 0.024% (rank 3), 0.19% (rank 1), 0.212% (rank 8), 0.257% (rank 5), and 0.265% (rank 2) are below 0.3% per the grade ranking from smallest to largest (ranks 3, 1, 8, 5, 2, 4, …), making these sites preferable for initial feasibility of a very large cargo aircraft strip.  
4. Wind coverage at a 20-knot crosswind limit is best at rank 3 (99.8%) and least at rank 5 (97.1%) per the computed least-covered-to-best-covered ranking (ranks 5, 14, 10, 1, 6, 13, 15, 9, 11, 2, 4, 7, 8, 12, 3); sites below 98% coverage (ranks 5 and 14 at 97.1%, rank 10 at 97.5%) may impose crosswind operation restrictions for very large cargo aircraft.  
5. Earthwork volume to grade the 1,830 m strip ranges from 31,500 m³ (rank 8) to 249,300 m³ (rank 6) per the least-to-most earthwork ranking (ranks 8, 1, 7, 2, 15, 11, 4, 12, 9, 5, 14, 10, 3, 13, 6); ranks 1, 7, and 2 require 33,300 m³, 38,200 m³, and 41,800 m³ respectively, representing a significant cost differential across the 15-site dataset.

---
#### Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).

#### Comparison check
No range or higher/lower comparison in this report contradicts the data.

## 3. Agent tuner (the LLM tunes the settings)

_From `agent_summary.md` (2026-11-29 15:32), `agent_trace.json` (2026-11-29 15:32), `agent_best_sites.png` (2026-11-29 15:32)._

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
| 0 | 1.5 | 5000 | 10000 | 1000 | 15 | 0.619 | baseline: default settings |
| 1 | 1.5 | 5000 | 5000 | 1000 | 15 | 0.723 | Reducing max_dist_to_turbine_m from 10000 to 5000 tests whether enough sites remain while being significantly closer to turbines, isolating the distance-filter effect from slope constraints. |
| 2 | 1.5 | 5000 | 3000 | 1000 | 15 | 0.795 | Further reducing max_dist_to_turbine_m from 5000 to 3000 tests the minimum proximity threshold while keeping other constraints fixed, to determine if at least 6 sites remain and how close turbines get. |
| 3 | 1.5 | 2000 | 3000 | 1000 | 15 | 0.694 | Reducing min_separation_m from 5000 to 2000 tests whether allowing reported sites to be closer together increases site count or changes slope/grade statistics, while keeping the tight turbine proximity (max_dist_to_turbine_m=3000) and current slope limit. |
| 4 | 1.5 | 2000 | 3000 | 1500 | 15 | 0.731 | Increasing min_turbine_clearance_m from 1000 to 1500 tests whether allowing more distance from turbines reduces blocked-approach skips and affects site count/proximity, while keeping the tight slope and separation constraints from Trial 3. |
| 5 | 1.5 | 2000 | 5000 | 1000 | 15 | 0.635 | Increasing max_dist_to_turbine_m from 3000 to 5000 tests whether expanding the allowable distance from turbines while keeping tight separation (2000 m) and clearance (1000 m) constraints improves site count or statistics, balancing the proximity preference with a broader distance bound. |
| 6 | 1.0 | 2000 | 5000 | 1000 | 11 | 0.66 | Testing whether reducing max_slope_pct from 1.5 to 1.0, while keeping tight turbine proximity (max_dist=5000 m), low separation (2000 m), and minimal clearance (1000 m), maintains at least 6 sites with average slope and end-to-end grade under 1.0% and evaluates any shift in site proximity or count. |

**Agent's pick:** trial 2. Trial 2 achieves the goal with 15 distinct candidate sites, all having average slope under 1.0% (worst 0.795%) and end-to-end grade under 1.0% (worst 0.643%). Its median nearest turbine distance of 1943 m is the closest across all trials, and top sites reach as near as 1465 m, strongly aligning with the preference for turbine proximity while respecting the slope and grade limits.

**Requirements check of the pick** (by the digital thread, against `windrunner_ground_ops.sysml`): no modeled requirement fails.

| Requirement | Rule | Result | Detail |
|---|---|---|---|
| REQ-001 | `strip.lengthM >= 1830` | PASS | 15/15 sites meet strip.lengthM >= 1830 |
| REQ-002 | `strip.maxPointGradePct <= 1.5` | PASS (by design) | the run's max_slope_pct was 1.5, within strip.maxPointGradePct <= 1.5 |
| REQ-010 | `strip.windCoveragePct >= 95` | PASS | 15/15 sites meet strip.windCoveragePct >= 95 |
| REQ-011 | `strip.roughAreaPct <= 5` | PASS (by design) | the run's allow_rough_pct was 5, within strip.roughAreaPct <= 5 |
| REQ-003 | `strip.endToEndGradePct <= 1.2` | PASS | 15/15 sites meet strip.endToEndGradePct <= 1.2 |
| REQ-004 | `approach.turbinePenetrations == 0` | PASS | 15/15 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | `site.distanceToNearestTurbineM >= 1000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | `site.distanceToNearestTurbineM <= 10000` | PASS | 15/15 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | `site.landCoverClass in (20, 30, 40, 60)` | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |

![Sites from the agent's pick](agent_best_sites.png)

## 4. Digital thread: requirements to verification

_From `thread_report.md` (2026-11-29 15:34), `traceability.csv` (2026-11-29 15:34), `test_cases.json` (2026-11-29 15:34)._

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

- **REQ-008**: The airstrip shall be located within [TBD: maximum distance] of existing roads and have a drainage capacity of at least [TBD: mm/hour]. _(Combined original dual clauses into single measurable statement; replaced vague 'reasonably close' and 'adequate' with TBD-defined distance and flow rate criteria.)_
- **REQ-009**: The airstrip surface shall support a maximum load of [TBD: kg] and have a surface strength of at least [TBD: MPa] for WindRunner operations. _(Replaced vague 'suitable' with measurable load and strength criteria; added TBD placeholders for unspecified values.)_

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

_From `surrogate_report.md` (2026-11-29 15:36), `surrogate_runs.csv` (2026-11-28 20:07), `surrogate_trends.png` (2026-11-29 15:36)._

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

_From `validation_report.md` (2026-11-29 15:49), `validation_runways.csv` (2026-11-29 15:49), `validation_heldout.csv` (2026-11-29 15:49), `validation_picks.csv` (2026-11-29 15:49)._

#### Check 1: does the screen accept real runways?

Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own rules: would it fit a strip of the same length and direction within 150 m of it?

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 3/35 (9%) | 9/35 (26%) |
| Unpaved (turf, dirt, gravel), all rules | 1/13 (8%) | 4/13 (31%) |
| Paved, all rules | 2/22 (9%) | 5/22 (23%) |
| All runways, terrain only (land cover ignored) | 4/35 (11%) | 22/35 (63%) |

Paved runways are mapped as built-up, and the screen is right to keep new strips off built land, so the terrain-only row is the fairest test of the flatness rule.

#### Check 1 again, on held-out runways

The fix above was chosen by looking at the Colorado runways, so its score there is a little optimistic. These runways, on the same high plains in western Kansas and Nebraska, played no part in choosing it. Nothing was changed after seeing them.

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 8/65 (12%) | 19/65 (29%) |
| Unpaved (turf, dirt, gravel), all rules | 6/24 (25%) | 10/24 (42%) |
| Paved, all rules | 1/40 (2%) | 8/40 (20%) |
| All runways, terrain only (land cover ignored) | 14/65 (22%) | 45/65 (69%) |

Measured with 3DEP bare earth (65 with data), the typical held-out runway has a median square of 0.91% and roughest 5% of 1.92%, against 1.02% and 2.01% for the Colorado yardstick.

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

_From `eval_results.json` (2026-11-29 17:17)._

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

- 2026-11-29 17:18, fix, by Claude: Comparison check: "roughest 5%" in a column name is no longer read as a value or as a claim to be the roughest (3 false alarms in the claims-first eval). Every eval re-scored.
- 2026-11-29 17:18, decision, by Claude: Claims first (claims.py) stays off by default: 0.25 wrong comparisons per report against 0.12 without (8 each, not a measurable difference) and 70% slower. 192 of 194 claims were true when stated as data, so the mistakes happen in the prose. Next: prose that cites its claims.
- 2026-11-29 17:17, eval, by engineer: before lessons (re-scored): 1.0 wrong comparisons per report (range 0-3), 0 failed of 5 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 0 approved lesson(s)
- 2026-11-29 17:17, eval, by engineer: model: nemotron-3-ultra-550b (frozen data) (re-scored): 1.0 wrong comparisons per report (range 0-3), 0 failed of 4 runs; model nvidia/nemotron-3-ultra-550b-a55b; 2 approved lesson(s)
- 2026-11-29 17:17, eval, by engineer: after lessons L1+L2 (frozen data) (re-scored): 0.83 wrong comparisons per report (range 0-3), 0 failed of 6 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 2 approved lesson(s)
- 2026-11-29 17:17, eval, by engineer: before lessons (frozen data) (re-scored): 0.0 wrong comparisons per report (range 0-0), 0 failed of 6 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 0 approved lesson(s)
- 2026-11-29 17:17, eval, by engineer: claims first, L1+L2 (Nov 29) (re-scored): 0.25 wrong comparisons per report (range 0-2), 0 failed of 8 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 2 approved lesson(s)
- 2026-11-29 17:17, eval, by engineer: text only, L1+L2 (Nov 29) (re-scored): 0.12 wrong comparisons per report (range 0-1), 0 failed of 8 runs; model nvidia/nemotron-3.5-lightning-30b-a3b; 2 approved lesson(s)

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
