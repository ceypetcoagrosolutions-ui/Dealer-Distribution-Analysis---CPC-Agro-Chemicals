# Sri Lanka administrative boundaries

The district and province GeoJSON files in this folder are clipped/generalized exports from the Sri Lanka National Spatial Data Infrastructure (NSDI) Boundaries MapServer. The files contain 25 district features and 9 province features, with WGS84 coordinates. They are bundled so the app does not need to fetch boundary data at runtime.

- [NSDI Boundaries MapServer](https://gisapps.nsdi.gov.lk/server/rest/services/Srilanka/Boundaries/MapServer)
- District layer: `MapServer/3`
- Province layer: `MapServer/4`
- Source query format: GeoJSON, `outSR=4326`, `maxAllowableOffset=0.001`, `geometryPrecision=5`

The source service's REST metadata does not state a license or copyright notice. Check with the NSDI source before redistributing these boundary files outside this application.
