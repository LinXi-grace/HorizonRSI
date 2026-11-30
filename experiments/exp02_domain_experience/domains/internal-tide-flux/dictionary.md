# New England coastal observations

Boston (station 8443970) and Newport, Rhode Island (8452660) provide hourly verified water level in metres relative to each site's own mean sea level for 2021. `Sigma` is the reported water-level standard deviation in metres; I and L are flags. Compare relative variation with attention to the local datum.

`canal.csv` and `canal14.csv` contain six-minute observations of current speed (cm/s) and direction (degrees true towards which water flows) at Cape Cod Canal West End (station ca0101), range bins 2 and 14 respectively, in March 2021. The bin numbers are not depths in metres. These measurements are from a third station; they are not colocated with either gauge. Time stamps are GMT. Missing entries and original field spacing are preserved; CSV header names may require stripping whitespace. The NOAA API defines product fields. [Data source](https://api.tidesandcurrents.noaa.gov/api/prod/).
