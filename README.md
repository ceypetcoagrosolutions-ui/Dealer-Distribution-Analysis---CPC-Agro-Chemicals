# Sri Lanka Dealer Distribution Intelligence

Interactive Streamlit dashboard for the CPC Agro dealer master and supplied field-officer dealer lists.

## Run locally

1. Open PowerShell in this folder.
2. Create and activate an environment, then install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Start the dashboard:

   ```powershell
   streamlit run app.py
   ```

Keep `Dealer_Analysis_2026_v1.xlsx`, `CPC_Agro_Dealer_Distribution_Analysis.xlsx`, the `Field officers active dealer list` folder, and `data/boundaries` beside `app.py` in their current layout. Boundary files are bundled locally. The OpenStreetMap background tiles and optional Google Fonts require an internet connection; area boundaries and counts are bundled with the app.

## Dashboard contents

- Interactive district and province choropleths colored by dealer count, selected-dealer share, dealer density, field-officer-list dealers, reported sales, or matched-area sales share. The scale is shown below the map so it does not cover the geography.
- Click-to-filter map, province/district selectors, dealer category and field-officer-list filters, plus a dealer heat overlay.
- Coverage KPIs, dealer-type mix, district and province comparisons, a rotatable 3D district plot, distribution statistics, and generated findings.
- Seasonal sales by customer segment and dealer, customer lifecycle status, CPC region and SAP sales-district aggregates.
- Season-length normalized sales per day and month, indices based at Maha 2023/24, a six-season trend/CAGR, and a segment-level run-rate bridge. The trend is descriptive; the seasonal aggregates do not support confidence intervals.
- Yala 2025–2026 revenue waterfall, same-crop segment churn and retained-cohort value rates, scored lost-dealer review list, and region/district contributions to the sales change.
- Filtered CSV and Excel downloads, chart PNG export (Kaleido), and a Markdown management brief.
- Methodology and source-quality notes in the dashboard.

## Data interpretation

The geographic dealer map continues to use unique `Acc No` values from `Dealer_Analysis_2026_v1.xlsx`. Duplicate source records are combined; accounts with conflicting district values remain in totals but are not assigned to a mapped district. Dealer district text is normalized to official district boundary names and province is derived from the boundary crosswalk. Field-officer roster membership is shown as list presence only; it does not imply SAP active/inactive status.

Seasonal customer analysis uses `fact_sap_soldto_season` joined to `dim_dealer` by normalized exact SAP name. The workbook's cached `dealer_key` formulas point to a missing mapping sheet, so the app rebuilds this join from the source name columns and reports any unmatched rows. Seasonal quantity is the quantity as reported by SAP and may combine units. Customer sales are not assigned to dealer districts because `dim_dealer.district_key` is unpopulated; district sales remain separate SAP aggregate totals and are not customer-level allocations. The CPC region aggregates also do not have an official district crosswalk.

## Geography source

Bundled generalized WGS84 boundaries were exported from the Sri Lanka NSDI [Boundaries MapServer](https://gisapps.nsdi.gov.lk/server/rest/services/Srilanka/Boundaries/MapServer), district layer 3 and province layer 4. The source service does not state a redistribution license; see `data/boundaries/README.md`.



