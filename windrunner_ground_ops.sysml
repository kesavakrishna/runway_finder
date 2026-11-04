// WindRunner ground operations: airstrip siting (demo model)
// A small, simplified SysML v2-style textual model written for this demo. It has not been
// validated in a SysML tool (Genesys, Cameo, etc.); it shows the structure, not tool-ready syntax.
// Requirement IDs match requirements.json, which stands in for the requirements tool (e.g. Jama).

package WindRunnerGroundOps {

    // ------------------------------------------------------------------ structure
    part def Airstrip {
        doc /* A semi-prepared landing strip, as screened by the GIS site screen. */
        attribute lengthM : ScalarValues::Real;
        attribute maxPointGradePct : ScalarValues::Real;
        attribute endToEndGradePct : ScalarValues::Real;
    }

    part def ApproachSurface {
        doc /* Simplified obstacle surface rising from each end of the strip. */
        attribute lengthM : ScalarValues::Real;
        attribute slopeRatio : ScalarValues::Real;
        attribute turbinePenetrations : ScalarValues::Integer;
    }

    part def Site {
        doc /* A candidate location near a wind farm. */
        attribute distanceToNearestTurbineM : ScalarValues::Real;
        attribute landCoverClass : ScalarValues::Integer;
        part strip : Airstrip;
        part approach : ApproachSurface;
    }

    // ------------------------------------------------------------------ requirements
    requirement def <'REQ-001'> MinStripLength {
        doc /* The airstrip shall provide a usable length of at least 1,830 m. */
        subject strip : Airstrip;
        require constraint { strip.lengthM >= 1830 }
    }

    requirement def <'REQ-002'> MaxLocalGrade {
        doc /* The airstrip ground slope shall not exceed 1.5% at any point along the strip. */
        subject strip : Airstrip;
        require constraint { strip.maxPointGradePct <= 1.5 }
    }

    requirement def <'REQ-003'> MaxEndToEndGrade {
        doc /* End-to-end grade limit. */
        subject strip : Airstrip;
        require constraint { strip.endToEndGradePct <= 1.2 }
    }

    requirement def <'REQ-004'> ClearApproach {
        doc /* No turbine may penetrate the approach surface at either end. */
        subject approach : ApproachSurface;
        require constraint { approach.turbinePenetrations == 0 }
    }

    requirement def <'REQ-005'> TurbineClearance {
        doc /* Minimum distance from the strip center to the nearest turbine. */
        subject site : Site;
        require constraint { site.distanceToNearestTurbineM >= 1000 }
    }

    requirement def <'REQ-006'> WindFarmProximity {
        doc /* Maximum distance from the strip center to the nearest turbine. */
        subject site : Site;
        require constraint { site.distanceToNearestTurbineM <= 10000 }
    }

    requirement def <'REQ-007'> SuitableLandCover {
        doc /* Allowed ESA WorldCover classes: 20 shrubland, 30 grassland, 40 cropland, 60 bare. */
        subject site : Site;
        require constraint { site.landCoverClass in (20, 30, 40, 60) }
    }

    // REQ-008, REQ-009 and REQ-010 are not modeled yet.

    // ------------------------------------------------------------------ usages and traceability
    part candidateSite : Site;

    requirement minStripLength : MinStripLength;
    requirement maxLocalGrade : MaxLocalGrade;
    requirement maxEndToEndGrade : MaxEndToEndGrade;
    requirement clearApproach : ClearApproach;
    requirement turbineClearance : TurbineClearance;
    requirement windFarmProximity : WindFarmProximity;
    requirement suitableLandCover : SuitableLandCover;

    satisfy minStripLength by candidateSite.strip;
    satisfy maxLocalGrade by candidateSite.strip;
    satisfy maxEndToEndGrade by candidateSite.strip;
    satisfy clearApproach by candidateSite.approach;
    satisfy turbineClearance by candidateSite;
    satisfy windFarmProximity by candidateSite;
    satisfy suitableLandCover by candidateSite;
}
