# WindRunner airstrip screen: site report

## Summary
The screen evaluated 15 ranked candidate sites for a 1,830 m semi-prepared airstrip, prioritizing flatter terrain. As stated in the computed facts, mean slope increases from rank 1 (0.401%) through rank 15 (0.619%), making rank 1 the flattest and rank 15 the steepest. Four sites (ranks 3, 6, 10, 13) were flagged as rough by the ground check, indicating their steepest 5% of ground exceeds typical runway smoothness. As stated in the computed facts, distances to the nearest wind turbine range from 1,006 m (rank 14, closest) to 9,961 m (rank 7, farthest).

## Site-by-site notes
- **Rank 1 (10/28):** mean slope 0.401%, elevation 1,649.4 m, nearest turbine 2,970 m, no Part 77 penetrations, ground check flat, end-to-end grade 0.19%.
- **Rank 2 (02/20):** mean slope 0.457%, elevation 1,653.2 m, nearest turbine 7,093 m, no penetrations, ground check flat, end-to-end grade 0.265%.
- **Rank 3 (18/36):** mean slope 0.474%, elevation 1,731.8 m, nearest turbine 9,648 m, no penetrations, ground check rough, end-to-end grade 0.024%.
- **Rank 4 (02/20):** mean slope 0.49%, elevation 1,696.4 m, nearest turbine 4,924 m, no penetrations, ground check flat, end-to-end grade 0.337%.
- **Rank 5 (08/26):** mean slope 0.491%, elevation 1,686.5 m, nearest turbine 4,640 m, no penetrations, ground check flat, end-to-end grade 0.257%.
- **Rank 6 (10/28):** mean slope 0.5%, elevation 1,652.2 m, nearest turbine 5,844 m, no penetrations, ground check rough, end-to-end grade 0.422%.
- **Rank 7 (15/33):** mean slope 0.5%, elevation 1,649.7 m, nearest turbine 9,961 m, no penetrations, ground check flat, end-to-end grade 0.382%.
- **Rank 8 (15/33):** mean slope 0.513%, elevation 1,685.1 m, nearest turbine 4,375 m, no penetrations, ground check flat, end-to-end grade 0.212%.
- **Rank 9 (03/21):** mean slope 0.53%, elevation 1,720.1 m, nearest turbine 1,922 m, no penetrations, ground check flat, end-to-end grade 0.356%.
- **Rank 10 (06/24):** mean slope 0.542%, elevation 1,584.0 m, nearest turbine 1,465 m, no penetrations, ground check rough, end-to-end grade 0.41%.
- **Rank 11 (14/32):** mean slope 0.551%, elevation 1,619.5 m, nearest turbine 8,880 m, no penetrations, ground check flat, end-to-end grade 0.437%.
- **Rank 12 (15/33):** mean slope 0.578%, elevation 1,769.7 m, nearest turbine 7,270 m, no penetrations, ground check flat, end-to-end grade 0.452%.
- **Rank 13 (10/28):** mean slope 0.59%, elevation 1,713.9 m, nearest turbine 8,250 m, no penetrations, ground check rough, end-to-end grade 0.425%.
- **Rank 14 (08/26):** mean slope 0.607%, elevation 1,621.9 m, nearest turbine 1,006 m, no penetrations, ground check flat, end-to-end grade 0.454%.
- **Rank 15 (10/28):** mean slope 0.619%, elevation 1,664.7 m, nearest turbine 2,858 m, no penetrations, ground check flat, end-to-end grade 0.602%.

## Trade-offs between the top sites
Using the computed fact orderings: mean slope increases from ranks 1 through 15; end-to-end grade increases from ranks 3 through 15 (smallest grade 0.024% at rank 3); ground p95 smoothness decreases from ranks 9 through 10 (smoothest 0.98% at rank 9); elevation increases from ranks 10 through 12 (lowest 1,584.0 m at rank 10, highest 1,769.7 m at rank 12); nearest turbine distance decreases from ranks 7 through 14 (farthest 9,961 m at rank 7, closest 1,006 m at rank 14). These orderings reveal trade-offs: Rank 1 offers the flattest mean slope (0.401%) but has a turbine distance of 2,970 m. Rank 3 achieves the smallest end-to-end grade (0.024%) but is flagged rough and has the most distant turbine (9,648 m). Rank 9 has the smoothest ground p95 (0.98%) but a higher mean slope (0.53%) and elevation (1,720.1 m). Rank 10 has the lowest elevation (1,584.0 m) but is flagged rough and has a relatively close turbine (1,465 m). No site optimizes all criteria, so priority must be assigned to the most critical factors for the airstrip design.

## What this screen cannot tell us
- Elevation is derived from a 30 m Copernicus GLO-30 surface model smoothed over 90 m; it is too coarse for precise engineering design, though the ground_check column re-measures each site with finer bare-earth data.
- The screen does not assess soil bearing strength, drainage capacity, flood zones, wetlands, land ownership, roads, power lines, or detailed airspace data.
- Runway orientation was chosen for flatness, not for prevailing winds; wind pattern compatibility is unknown.
- No earthwork (cut-and-fill) estimate is provided; sites are screened as-is.
- Aircraft performance at this elevation and temperature is not modeled.
- The approach-surface dimensions are approximate, not the exact FAA Part 77 values.
- Narrow roads and some land-cover features may be missed by the ESA WorldCover 2021 resampled data.

## Recommended next checks
1. Obtain high-resolution LiDAR or bathymetric elevation data to refine ground-smoothness and cut-and-fill analysis beyond the 30 m model.
2. Conduct geotechnical investigations to evaluate soil bearing strength and drainage at candidate sites.
3. Perform precise FAA Part 77 approach surface analysis with exact dimensions and obstacle identification.
4. Map land ownership, easements, and any restricted or protected areas within the site boundaries.
5. Model aircraft takeoff and landing performance under expected temperature and elevation conditions, incorporating runway gradient and surface roughness.

---
## Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).

## Comparison check
No range or higher/lower comparison in this report contradicts the data.
