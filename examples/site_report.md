# WindRunner airstrip screen: site report

## Summary
The screen identified 15 candidate sites for a 1,830 m semi-prepared airstrip, all with mean ground slopes between 0.401% and 0.619% within the 1.5% maximum slope threshold. Elevations range from 1,584.0 m (rank 10) to 1,769.7 m (rank 12), and nearest wind turbines vary from 1,465 m (rank 10) to 9,961 m (rank 7), all exceeding the 1,000 m minimum clearance. Four sites (ranks 3, 6, 10, 13) were flagged as ground roughness requiring closer evaluation, while the remaining 11 have flat ground checks. All sites show zero Part 77 approach surface penetrations.

## Site-by-site notes
**Rank 1**: mean_slope 0.401% (flattest), end-to-end grade 0.19%, elevation 1,649.4 m, nearest turbine 2,970 m, ground p95 slope 1.01%, flat ground check, zero Part 77 penetrations.  
**Rank 2**: mean_slope 0.457%, end-to-end grade 0.265%, elevation 1,653.2 m, nearest turbine 7,093 m, ground p95 slope 1.07%, flat ground check, zero Part 77 penetrations.  
**Rank 3**: mean_slope 0.474%, end-to-end grade 0.024%, elevation 1,731.8 m, nearest turbine 9,648 m, ground p95 slope 2.27%, rough ground check, zero Part 77 penetrations.  
**Rank 4**: mean_slope 0.49%, end-to-end grade 0.337%, elevation 1,696.4 m, nearest turbine 4,924 m, ground p95 slope 1.35%, flat ground check, zero Part 77 penetrations.  
**Rank 5**: mean_slope 0.491%, end-to-end grade 0.257%, elevation 1,686.5 m, nearest turbine 4,640 m, ground p95 slope 1.31%, flat ground check, zero Part 77 penetrations.  
**Rank 6**: mean_slope 0.50%, end-to-end grade 0.422%, elevation 1,652.2 m, nearest turbine 5,844 m, ground p95 slope 2.31%, rough ground check, zero Part 77 penetrations.  
**Rank 7**: mean_slope 0.50%, end-to-end grade 0.382%, elevation 1,649.7 m, nearest turbine 9,961 m, ground p95 slope 1.17%, flat ground check, zero Part 77 penetrations.  
**Rank 8**: mean_slope 0.513%, end-to-end grade 0.212%, elevation 1,685.1 m, nearest turbine 4,375 m, ground p95 slope 1.32%, flat ground check, zero Part 77 penetrations.  
**Rank 9**: mean_slope 0.53%, end-to-end grade 0.356%, elevation 1,720.1 m, nearest turbine 1,922 m, ground p95 slope 0.98%, flat ground check, zero Part 77 penetrations.  
**Rank 10**: mean_slope 0.542%, end-to-end grade 0.41%, elevation 1,584.0 m, nearest turbine 1,465 m, ground p95 slope 3.84%, rough ground check, zero Part 77 penetrations.  
**Rank 11**: mean_slope 0.551%, end-to-end grade 0.437%, elevation 1,619.5 m, nearest turbine 8,880 m, ground p95 slope 1.06%, flat ground check, zero Part 77 penetrations.  
**Rank 12**: mean_slope 0.578%, end-to-end grade 0.452%, elevation 1,769.7 m, nearest turbine 7,270 m, ground p95 slope 0.98%, flat ground check, zero Part 77 penetrations.  
**Rank 13**: mean_slope 0.59%, end-to-end grade 0.425%, elevation 1,713.9 m, nearest turbine 8,250 m, ground p95 slope 3.63%, rough ground check, zero Part 77 penetrations.  
**Rank 14**: mean_slope 0.607%, end-to-end grade 0.454%, elevation 1,621.9 m, nearest turbine 1,006 m, ground p95 slope 1.11%, flat ground check, zero Part 77 penetrations.  
**Rank 15**: mean_slope 0.619%, end-to-end grade 0.602%, elevation 1,664.7 m, nearest turbine 2,858 m, ground p95 slope 1.04%, flat ground check, zero Part 77 penetrations.

## Trade-offs between the top sites
Rank 1 offers the flattest mean slope (0.401%) and lowest end-to-end grade (0.19%), but its nearest turbine is only 2,970 m away, which is the smallest separation among the top-ranked sites. Rank 2 has a slightly higher mean slope (0.457%) and grade (0.265%), but doubles the turbine separation at 7,093 m, with still-flat ground. Rank 4 achieves a moderate mean slope (0.49%) and flat ground, but has the highest end-to-end grade (0.337%) among the top four and a relatively short turbine distance of 4,924 m. Rank 5 posts a mean slope of 0.491% and flat ground with a turbine distance of 4,640 m and a grade of 0.257%. All four sites have zero Part 77 penetrations and ground p95 slopes below 1.35%, but ranks 1 and 2 provide the greatest turbine clearance, while ranks 4 and 5 sit at lower elevations (1,696.4 m and 1,686.5 m) than rank 1 (1,649.4 m). The tightest trade-off is between mean slope and turbine separation: the absolute flattest site (rank 1) has the closest turbine, whereas the second-flattest (rank 2) more than doubles that distance at a modest slope increase.

## What this screen cannot tell us
The screen does not evaluate soil bearing strength, drainage, flood risk, or wetland conditions. It does not incorporate land ownership, access roads, power lines, or other infrastructure. Earthwork cut-and-fill estimates are not provided, nor is aircraft performance modeling at this elevation and temperature. The elevation model reflects 30 m Copernicus GLO-30 smoothed over 90 m, and the ground_check column re-measures with finer bare-earth data, but the original elevations remain coarse. Wind farm wake effects, seasonal wind variation, and exact Part 77 approach surface dimensions are also unmodeled. No data on narrow roads or land cover details below the 30 m resolution are included.

## Recommended next checks
1. Conduct geotechnical soil testing and bearing capacity analysis at candidate sites.  
2. Perform high-resolution DEM-based earthwork quantification (cut/fill) for each site.  
3. Validate approach surfaces using exact FAA Part 77 dimensions and obstruction survey data.  
4. Assess seasonal wind patterns and wind farm wake turbulence impacts on runway operations.  
5. Review land use, ownership, and access road feasibility for each site.  
6. Model aircraft performance under hot-and-high conditions at the observed elevation ranges.

---
## Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).
