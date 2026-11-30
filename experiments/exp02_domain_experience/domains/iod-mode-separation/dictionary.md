# Observations

`buoys.csv` contains daily surface measurements from moored buoys in the equatorial Pacific extracted from the UCI archive's `tao-all2.dat.gz`. Dates are ISO calendar dates. The row number is the archive's observation number. Locations are recorded in signed degrees north and east, with western longitudes negative. Wind components are in m/s, relative humidity in percent and temperatures in degrees Celsius. Blank values represent the archive's period missing-value indicator. Coordinates can vary around a deployment; the row ID does not identify a buoy. Rows preserve their original ordering and are not globally time-sorted. Measurements span 1980–1998, with evolving spatial coverage.

`soi_monthly.csv` contains the monthly CPC Southern Oscillation Index for 1970–2000. It is an independent atmospheric index based on pressure at Tahiti and Darwin. Its units are standardized index units. Month numbers range from January (1) to December (12). It has a different time resolution and a longer record than the buoy observations.

Source attribution: NOAA PMEL / TOGA-TAO, archived by the UCI Machine Learning Repository as [El Niño](https://archive.ics.uci.edu/dataset/122/el+nino), CC BY 4.0. Historical SOI from [NOAA CPC via PSL](https://psl.noaa.gov/data/correlation/soi.data). Both tables have been reformatted. No gaps have been filled.
