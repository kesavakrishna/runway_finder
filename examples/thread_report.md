# WindRunner airstrip siting: digital thread report

_Illustrative requirements and model written for this demo; not Radia data._

## Summary

10 requirements: 6 OK, 4 need attention (section 7). The screen, run with settings taken from the model, found 4 site(s).

## 1. Requirements quality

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

- **REQ-008**: The airstrip shall be located within [TBD: what must be decided] of existing roads and have drainage capacity of at least [TBD: what must be decided]. _(Original requirement combined proximity to roads and drainage adequacy, which were vague and unmeasurable. Rewritten as a single requirement using 'shall' with two measurable clauses. Both quantitative limits are placeholders [TBD: what must be decided] to be determined by engineering analysis.)_
- **REQ-009**: The airstrip surface shall have a load-bearing capacity of at least [TBD: what must be decided] and a surface friction coefficient of at least [TBD: what must be decided] for WindRunner operations. _(Vague term 'suitable' replaced with two explicit, measurable engineering criteria. 'Shall' used once to denote obligation. Placeholders indicate required load and friction values to be decided based on WindRunner specifications.)_

## 2. Model validation (model vs. requirement text vs. code)

- **REQ-003**: model says strip.endToEndGradePct <= 1.2, but the requirement text says: "The elevation difference between the two ends of the airstrip shall not exceed 1.0% of its length."

## 3. Screen settings derived from the model

| Setting | Value | Set by |
|---|---|---|
| strip_length_m | 1830 | REQ-001 |
| max_slope_pct | 1.5 | REQ-002 |
| min_turbine_clearance_m | 1000 | REQ-005 |
| max_dist_to_turbine_m | 10000 | REQ-006 |

## 4. Verification against the screen's results

| Req | Result | Detail |
|---|---|---|
| REQ-001 | PASS | 4/4 sites meet strip.lengthM >= 1830 |
| REQ-002 | PASS (by design) | enforced by screen setting derived from REQ-002; every reported site satisfies it |
| REQ-003 | PASS | 4/4 sites meet strip.endToEndGradePct <= 1.2; under the text's 1.0 instead, 4/4 would pass |
| REQ-004 | PASS | 4/4 sites meet approach.turbinePenetrations == 0 |
| REQ-005 | PASS | 4/4 sites meet site.distanceToNearestTurbineM >= 1000 |
| REQ-006 | PASS | 4/4 sites meet site.distanceToNearestTurbineM <= 10000 |
| REQ-007 | PASS (by design) | enforced by the screen's land-cover filter; every reported site satisfies it |

## 5. Test cases

16 accepted test case(s), saved in test_cases.json.

Rejected 1 LLM-drafted test(s):
- LLM-REQ-010-01 (REQ-010): pass criteria leave out the requirement's threshold

## 6. Traceability matrix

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

## 7. What needs attention

- **REQ-003 (Maximum end-to-end grade)**: the model and the requirement text disagree; decide which is right, then fix the other.
- **REQ-008 (Access and drainage)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-009 (Surface)**: rewrite it so it is singular and measurable (section 1); add it to the system model with a constraint the screen or a test can check.
- **REQ-010 (Wind alignment)**: add it to the system model with a constraint the screen or a test can check.
