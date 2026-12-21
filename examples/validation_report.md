# Validation: the screen against the real world

## Check 1: does the screen accept real runways?

Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own rules: would it fit a strip of the same length and direction within 150 m of it?

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 3/35 (9%) | 9/35 (26%) |
| Unpaved (turf, dirt, gravel), all rules | 1/13 (8%) | 4/13 (31%) |
| Paved, all rules | 2/22 (9%) | 5/22 (23%) |
| All runways, terrain only (land cover ignored) | 4/35 (11%) | 22/35 (63%) |
| Only runways that meet the rule on bare-earth data, terrain only | 3/8 (38%) | 8/8 (100%) |

Paved runways are mapped as built-up, and the screen is right to keep new strips off built land, so the terrain-only row is the fairest test of the flatness rule.

## Check 1 again, on held-out runways

The fix above was chosen by looking at the Colorado runways, so its score there is a little optimistic. These runways, on the same high plains in western Kansas and Nebraska, played no part in choosing it. Nothing was changed after seeing them.

| Runways accepted | Before (every square <= 1.5%) | After (smoothed, 5% may be rough) |
|---|---|---|
| All runways, all rules | 8/65 (12%) | 19/65 (29%) |
| Unpaved (turf, dirt, gravel), all rules | 6/24 (25%) | 10/24 (42%) |
| Paved, all rules | 1/40 (2%) | 8/40 (20%) |
| All runways, terrain only (land cover ignored) | 14/65 (22%) | 45/65 (69%) |
| Only runways that meet the rule on bare-earth data, terrain only | 13/25 (52%) | 24/25 (96%) |

Measured with 3DEP bare earth (65 with data), the typical held-out runway has a median square of 0.91% and roughest 5% of 1.92%, against 1.02% and 2.01% for the Colorado yardstick.

## Check 2: are the screen's picks really flat?

Every pick is measured again with USGS 3DEP bare-earth elevation (10 m, averaged to 30 m). The yardstick is the typical real runway, measured the same way (35 runways with data): median square 1.02%, roughest 5% of squares 2.01%, end to end 0.51%. A pick passes if its typical and roughest squares are no worse than that.

| Rule | Sites picked | As flat as a real runway | Roughest 5% of squares, worst pick % |
|---|---|---|---|
| Before (every square <= 1.5%) | 4 | 4/4 (100%) | 1.18 |
| After (smoothed, 5% may be rough) | 15 | 11/15 (73%) | 2.97 |

Every pick under the new rule:

| Rank | Screen's end-to-end % | 3DEP median square % | 3DEP roughest 5% % | 3DEP end-to-end % | As flat as a real runway |
|---|---|---|---|---|---|
| 1 | 0.19 | 0.54 | 1.01 | 0.16 | yes |
| 2 | 0.33 | 0.44 | 1.49 | 0.29 | yes |
| 3 | 0.371 | 0.49 | 0.93 | 0.42 | yes |
| 4 | 0.422 | 0.94 | 2.31 | 0.56 | **no** |
| 5 | 0.229 | 0.6 | 1.18 | 0.28 | yes |
| 6 | 0.212 | 0.72 | 1.32 | 0.22 | yes |
| 7 | 0.42 | 0.65 | 1.35 | 0.41 | yes |
| 8 | 0.055 | 1.43 | 2.97 | 0.13 | **no** |
| 9 | 0.452 | 0.6 | 0.98 | 0.47 | yes |
| 10 | 0.454 | 0.56 | 1.11 | 0.54 | yes |
| 11 | 0.602 | 0.74 | 1.04 | 0.63 | yes |
| 12 | 0.387 | 0.7 | 1.4 | 0.45 | yes |
| 13 | 0.143 | 0.88 | 2.22 | 0.12 | **no** |
| 14 | 0.465 | 1.21 | 1.91 | 0.6 | **no** |
| 15 | 0.475 | 0.77 | 1.51 | 0.49 | yes |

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

## Every held-out runway tested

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

## Left out (0): end coordinates disagree with the listed length

None.
