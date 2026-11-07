# WindRunner airstrip screen: site report

## Summary
Four candidate sites were evaluated for a 1,830 m semi-prepared airstrip, ranked by mean slope with Site 1 (0.501%) flattest and Site 4 (0.707%) steepest. All four sites have zero Part 77 approach surface penetrations, and nearest turbine distances range from 2,881 m (Site 3) to 6,821 m (Site 2), exceeding the 1,000 m minimum turbine clearance. End-to-end grades vary from 0.19% (Site 1) to 0.606% (Site 3), and the screen's minimum turbine separation threshold of 5,000 m is met only by Site 2 (6,821 m), while Sites 1, 3, and 4 have closer turbines. All sites have mean slopes below the 1.5% maximum, but elevation ranges from 1,649.4 m (Site 1) to 1,683.2 m (Site 4).

## Site-by-site notes
**Site 1 (rank 1):** approx_runway 10/28, true_heading_deg 105.0, mean_slope_pct 0.501, end_to_end_grade_pct 0.19, elevation_m 1,649.4, nearest_turbine_m 2,970, part77_penetrations 0.  
**Site 2 (rank 2):** approx_runway 15/33, true_heading_deg 150.0, mean_slope_pct 0.625, end_to_end_grade_pct 0.404, elevation_m 1,656.5, nearest_turbine_m 6,821, part77_penetrations 0.  
**Site 3 (rank 3):** approx_runway 10/28, true_heading_deg 105.0, mean_slope_pct 0.678, end_to_end_grade_pct 0.606, elevation_m 1,664.7, nearest_turbine_m 2,881, part77_penetrations 0.  
**Site 4 (rank 4):** approx_runway 14/32, true_heading_deg 135.0, mean_slope_pct 0.707, end_to_end_grade_pct 0.33, elevation_m 1,683.2, nearest_turbine_m 4,392, part77_penetrations 0.

## Trade-offs between the top sites
Comparing the top-ranked sites: Site 1 has the lowest mean slope at 0.501% and the shallowest end-to-end grade at 0.19%, while Site 2 has a higher mean slope (0.625%) and steeper grade (0.404%), both still well below the 1.5% maximum. Site 2's nearest turbine is 6,821 m, the greatest distance among the four sites, providing the strongest turbine clearance, whereas Site 1's turbine is 2,970 m away. Site 1 sits at 1,649.4 m elevation, lower than Site 2's 1,656.5 m, which may affect aircraft performance but is within the dataset range. Site 3, though third-ranked, has the second-closest turbine at 2,881 m and the steepest end-to-end grade of 0.606% among the top three, while its mean slope of 0.678% is higher than Sites 1 and 2. All sites share zero Part 77 penetrations and runway headings of 105.0°, 150.0°, 105.0°, and 135.0° for ranks 1 through 4 respectively.

## What this screen cannot tell us
This screening cannot evaluate critical engineering factors such as soil bearing strength, drainage, or flood risk, as those data layers were not included. Elevation values derive from the 30 m Copernicus GLO-30 model, which includes buildings and trees and is too coarse for precise engineering design. Land cover data (ESA WorldCover 2021) may miss narrow roads or surface features. The Part 77 approach surface dimensions are approximate, not exact FAA values. Runway orientation was selected based on flatness, not prevailing wind conditions. No earthwork (cut-and-fill) estimates are provided; sites are screened as-is. Aircraft performance at the site elevations (1,649–1,683 m) and expected temperatures is not modeled. Additionally, land ownership, power lines, and airspace data are absent, meaning the ranked sites require validation with detailed surveys and complementary data before final selection.

## Recommended next checks
1. Conduct ground-truthing surveys to assess soil bearing strength, drainage, and frost depth at the top-ranked sites, as these factors were not captured in the current screen.  
2. Obtain high-resolution elevation data (e.g., LiDAR) to refine the 1,830 m strip profile and verify cut-and-fill requirements, given the coarse 30 m GLO-30 elevation model.  
3. Review exact FAA Part 77 approach surface dimensions and ensure turbine clearance meets certified design criteria beyond the simplified screen values.  
4. Check for nearby obstacles, power lines, and land ownership or usage restrictions not represented in the existing dataset.  
5. Model aircraft performance at the site elevations (1,649–1,683 m) and anticipated temperature conditions for the very large cargo aircraft, as performance was not assessed in this screen.

---
## Number check
Every number in this report matches a value in the input data (allowing rounding and m to km).
