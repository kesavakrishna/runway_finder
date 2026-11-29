# Validation: the screen against the real world

## Check 1: does the screen accept real runways?

Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own rules: would it fit a strip of the same length and direction within 150 m of it?

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 3/35 (9%) | 9/35 (26%) |
| Unpaved (turf, dirt, gravel), all rules | 1/13 (8%) | 4/13 (31%) |
| Paved, all rules | 2/22 (9%) | 5/22 (23%) |
| All runways, terrain only (land cover ignored) | 4/35 (11%) | 22/35 (63%) |

Paved runways are mapped as built-up, and the screen is right to keep new strips off built land, so the terrain-only row is the fairest test of the flatness rule.

## Check 2: are the screen's picks really flat?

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

## Every runway tested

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

## Left out (0): end coordinates disagree with the listed length

None.
