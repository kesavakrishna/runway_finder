// WindRunner ground operations: airstrip siting (demo model)
// A small, simplified SysML v2-style textual model written for this demo. It has not been
// validated in a SysML tool (Genesys, Cameo, etc.); it shows the structure, not tool-ready syntax.
// Requirement IDs match requirements.json, which stands in for the requirements tool (e.g. Jama).
//
// WHAT THIS FILE IS
//   In model-based systems engineering (MBSE), a system is described in a MODEL instead of in
//   documents: its parts, their properties, the requirements on them, and the links between them,
//   all in a structured form that software can read and check. SysML is the standard language for
//   these models. Tools like Genesys and Cameo usually show them as diagrams; SysML v2 also has a
//   text form, which is what this file imitates.
//   requirements.json says WHAT must be true, in words. This model says the same thing as rules
//   a computer can check, and links each rule to the part responsible for it.
//   digital_thread.py reads this file, uses its rules to set up the GIS screen, and checks that
//   the rules still agree with the words.
//
// HOW TO READ IT: definitions vs. usages
//   A "def" is a blueprint (part def Site = what any site looks like). A usage is an actual thing
//   made from a blueprint (candidateSite = one site, built from the Site blueprint). Like a
//   drawing of a bracket and the bracket made from it.
//
// NOTE FOR EDITING: digital_thread.py's small parser doesn't skip comments, so keep model syntax
// (curly braces, requirement or satisfy statements) out of comments, or it will be read as model.

package WindRunnerGroundOps {

    // ------------------------------------------------------------------ structure
    // The things in the system and their properties. Each "attribute" is a property with a type:
    // ScalarValues::Real is a decimal number, ScalarValues::Integer a whole number (both come from
    // SysML's standard library). The attribute names below are what digital_thread.py connects to
    // the GIS code (its ATTRIBUTE_MAP), e.g. Airstrip's lengthM drives the screen's strip length.

    // The runway itself.
    part def Airstrip {
        doc /* A semi-prepared landing strip, as screened by the GIS site screen. */
        attribute lengthM : ScalarValues::Real;
        attribute maxPointGradePct : ScalarValues::Real;
        attribute roughAreaPct : ScalarValues::Real;      // % of the strip's area steeper than maxPointGradePct
        attribute windCoveragePct : ScalarValues::Real;   // % of hours with crosswind within the limit
        attribute endToEndGradePct : ScalarValues::Real;
        attribute floodSoilPct : ScalarValues::Real;      // % of the strip's area on soil that floods
    }

    // The invisible landing ramp off each runway end (see approach_penetrations() in the GIS code).
    // Its lengthM and slopeRatio are declared but no constraint below uses them, so the ramp's
    // size (3,048 m at 34:1 in REQ-004's text) is not checked against the GIS code's values.
    part def ApproachSurface {
        doc /* Simplified obstacle surface rising from each end of the strip. */
        attribute lengthM : ScalarValues::Real;
        attribute slopeRatio : ScalarValues::Real;
        attribute turbinePenetrations : ScalarValues::Integer;
        attribute obstaclePenetrations : ScalarValues::Integer;     // power lines and FAA-listed obstacles
    }

    // A candidate location. "part strip : Airstrip" means every Site CONTAINS one Airstrip, called
    // strip, and one ApproachSurface, called approach. So the model reads: a site has a strip and a ramp.
    part def Site {
        doc /* A candidate location near a wind farm. */
        attribute distanceToNearestTurbineM : ScalarValues::Real;
        attribute landCoverClass : ScalarValues::Integer;
        part strip : Airstrip;
        part approach : ApproachSurface;
    }

    // ------------------------------------------------------------------ requirements
    // Each requirement definition has the same anatomy (using REQ-001 as the example):
    //   <'REQ-001'>         the ID, the same as in requirements.json; this is what links the two files
    //   MinStripLength      a name for the model
    //   doc                 the requirement text (here a copy or summary of the words)
    //   subject             what the requirement is about (here the Airstrip)
    //   require constraint  the rule a computer can check, e.g. the strip length must be at least 1830

    requirement def <'REQ-001'> MinStripLength {
        doc /* The airstrip shall provide a usable length of at least 1,830 m. */
        subject strip : Airstrip;
        require constraint { strip.lengthM >= 1830 }
    }

    requirement def <'REQ-002'> MaxLocalGrade {
        doc /* The airstrip's local ground slope, measured over 90 m, shall not exceed 1.5%. */
        subject strip : Airstrip;
        require constraint { strip.maxPointGradePct <= 1.5 }
    }

    // Added when real wind data (wind.py) made REQ-010 measurable. Its text used to say "within aircraft
    // limits", which no one could check; it now names 20 knots, the FAA design value for the largest
    // aircraft (the WindRunner's own limit isn't public). The 20 lives in wind.py; this checks the 95%.
    requirement def <'REQ-010'> WindCoverage {
        doc /* The airstrip shall be oriented so that the crosswind component is 20 knots or less for at least 95% of the time. */
        subject strip : Airstrip;
        require constraint { strip.windCoveragePct >= 95 }
    }

    // Added after validate.py tested the screen on real runways: with REQ-002 applied to EVERY point,
    // the screen rejected 31 of 35 real strips, because small height errors look like steep spots.
    // REQ-002 now says how slope is measured (over 90 m), and this allows a little rough ground.
    requirement def <'REQ-011'> RoughAreaAllowance {
        doc /* No more than 5% of the airstrip's area shall have a local grade above 1.5%. */
        subject strip : Airstrip;
        require constraint { strip.roughAreaPct <= 5 }
    }

    // Added when soil joined the search (soil_map.py): the flattest ground near a wind farm is often a
    // river bottom. "Occasionally" is USDA's word for a 5-50% chance of a flood in any year. Soil the survey
    // couldn't rate counts as dry here, and ponding isn't covered; soil.py looks for both afterwards.
    requirement def <'REQ-012'> FloodSoilLimit {
        doc /* No more than 5% of the airstrip's area shall lie on soil that the USDA soil survey rates as flooding occasionally or more often. */
        subject strip : Airstrip;
        require constraint { strip.floodSoilPct <= 5 }
    }

    // DEMO, PLANTED MISTAKE: the rule below allows 1.2, but REQ-003's text in requirements.json
    // says 1.0%. Notice the doc only says "End-to-end grade limit." with no number. When a model
    // paraphrases a requirement instead of quoting it, nobody reading the model sees the numbers
    // disagree. That is how drift hides, and why digital_thread.py compares them automatically.
    requirement def <'REQ-003'> MaxEndToEndGrade {
        doc /* End-to-end grade limit. */
        subject strip : Airstrip;
        require constraint { strip.endToEndGradePct <= 1.2 }
    }

    // "== 0": no turbine may poke through the ramp. The GIS screen reports this per site as
    // part77_penetrations.
    requirement def <'REQ-004'> ClearApproach {
        doc /* No turbine may penetrate the approach surface at either end. */
        subject approach : ApproachSurface;
        require constraint { approach.turbinePenetrations == 0 }
    }

    // Added with obstacles.py: a power line in the approach is as dangerous as a turbine. Power lines come
    // from OpenStreetMap (heights mostly assumed), towers and masts from the FAA. Reported as obstacle_penetrations.
    requirement def <'REQ-013'> ClearApproachObstacles {
        doc /* No power line, and no obstacle in the FAA Digital Obstacle File, shall penetrate the approach surface extending 3,048 m beyond each end of the airstrip at a 34:1 slope, or stand within 76 m of the runway centerline. */
        subject approach : ApproachSurface;
        require constraint { approach.obstaclePenetrations == 0 }
    }

    // REQ-005 and REQ-006 constrain the same attribute from both sides: at least 1,000 m from the
    // nearest turbine, and at most 10,000 m. Together they become the screen's 1-10 km band.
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

    // "in (...)" means the value must be one of the listed land-cover codes. digital_thread.py
    // checks this list against the GIS code's SUITABLE_LANDCOVER.
    requirement def <'REQ-007'> SuitableLandCover {
        doc /* Allowed ESA WorldCover classes: 20 shrubland, 30 grassland, 40 cropland, 60 bare. */
        subject site : Site;
        require constraint { site.landCoverClass in (20, 30, 40, 60) }
    }

    // REQ-008 and REQ-009 are not modeled yet.
    // DEMO, PLANTED GAP: digital_thread.py reports both as "not in model": they are too vague to turn
    // into a rule yet. REQ-012 covers flooding, but not the rest of REQ-008's "adequate drainage". (REQ-010 was in the same state until wind.py brought real wind data.)

    // ------------------------------------------------------------------ usages and traceability
    // The actual site being screened, built from the Site blueprint above.
    part candidateSite : Site;

    // One actual requirement made from each requirement definition (the same definition-vs-usage idea).
    requirement minStripLength : MinStripLength;
    requirement maxLocalGrade : MaxLocalGrade;
    requirement maxEndToEndGrade : MaxEndToEndGrade;
    requirement clearApproach : ClearApproach;
    requirement turbineClearance : TurbineClearance;
    requirement windFarmProximity : WindFarmProximity;
    requirement suitableLandCover : SuitableLandCover;
    requirement roughAreaAllowance : RoughAreaAllowance;
    requirement windCoverage : WindCoverage;
    requirement floodSoilLimit : FloodSoilLimit;
    requirement clearApproachObstacles : ClearApproachObstacles;

    // Traceability: each line below names the part RESPONSIBLE for meeting a requirement. The strip
    // meets the length and grade rules, the approach meets the clear-approach rule, and the site as a
    // whole meets the distance and land-cover rules. digital_thread.py reads these into the
    // "Satisfied by" column of its traceability matrix.
    satisfy minStripLength by candidateSite.strip;
    satisfy maxLocalGrade by candidateSite.strip;
    satisfy maxEndToEndGrade by candidateSite.strip;
    satisfy clearApproach by candidateSite.approach;
    satisfy turbineClearance by candidateSite;
    satisfy windFarmProximity by candidateSite;
    satisfy suitableLandCover by candidateSite;
    satisfy roughAreaAllowance by candidateSite.strip;
    satisfy windCoverage by candidateSite.strip;
    satisfy floodSoilLimit by candidateSite.strip;
    satisfy clearApproachObstacles by candidateSite.approach;
}
