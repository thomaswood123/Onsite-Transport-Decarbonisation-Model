# Files to download

Keep the original file names. Links marked * were not opened when this list was made.

## Priority 1: unlocks site-level results

The ABS and OpenStreetMap links were read from the publishers' own download pages on 22 Dec 2026.

| File | Link | Save to |
|---|---|---|
| ABS Energy Account, Table 4 | https://www.abs.gov.au/statistics/industry/energy/energy-account-australia/2024-25/46040DO0004.xlsx | 00_raw/abs |
| ABS business counts by area, industry and employment size (7.65 MB) | https://www.abs.gov.au/statistics/economy/business-indicators/counts-australian-businesses-including-entries-and-exits/jul2022-jun2026/8165DC08.xlsx | 00_raw/abs |
| ABS business counts by state, detailed industry and size (1.94 MB) | https://www.abs.gov.au/statistics/economy/business-indicators/counts-australian-businesses-including-entries-and-exits/jul2022-jun2026/8165DC02.xlsx | 00_raw/abs |
| OpenStreetMap Australia (938 MB) | https://download.geofabrik.de/australia-oceania/australia/australia-latest.osm.pbf | 00_raw/osm |
| Overture Maps places for Australia | No single-file link. Run the two commands below, or have the admin allow stac.overturemaps.org and overturemaps-us-west-2.s3.amazonaws.com | 00_raw/overture |

```
pip install overturemaps
overturemaps download --bbox=112.9,-43.8,153.7,-9.1 -f geoparquet --type=place -o australia_places.parquet
```

Area boundaries are no longer needed; the SERVO folder has them.

## Priority 2: checks and factors

| File | Link | Save to |
|---|---|---|
| National Greenhouse Accounts Factors 2025, workbook | https://www.dcceew.gov.au/climate-change/publications/national-greenhouse-accounts-factors * | 00_raw/factors |
| Australian Energy Statistics 2026, Table F | https://www.energy.gov.au/publications/australian-energy-update * (find the 2026 release) | 00_raw/energy_statistics |

## Priority 3: documents likely to hold fleet tables

| Document | Link |
|---|---|
| Hunter Valley Operations 2024 review | https://minedocs.com/28/HVO-Annual-Review-2024.pdf |
| Mount Thorley Warkworth 2020 operations plan (fleet in section 2.5.4) | https://minedocs.com/21/Mount-Thorley-Warkworth-MOP-2020.pdf |
| Mount Thorley Warkworth 2016 review | https://minedocs.com/20/Mount_Thorley_Warkworth_Annual_Review_12312016.pdf |
| Mount Pleasant approved operation, section 2 | https://machenergyaustralia.com.au/wp-content/uploads/4.-Section-2-Approved-MPO.pdf |
| Wilpinjong technical report, Table 29 | https://www.sec.gov/Archives/edgar/data/1064728/000106472824000021/btu_20231231xex962.htm |
| Mount Owen 2024 review | https://minedocs.com/29/MGO-Annual-Review-12312024.pdf |
| Ravensworth 2024 review | https://minedocs.com/29/Ravensworth-AREW-2024.pdf |
| Mangoola 2023 review | https://minedocs.com/26/Mangoola-Annual-Review-12312023.pdf |
| Boggabri 2022 review | https://idemitsu.com.au/wp-content/uploads/2016/02/310330-Boggabri-Coal-Mine-AR-22_.pdf |
| Caval Ridge impact statement, project description | https://eisdocs.dsdip.qld.gov.au/Bowen%20Basin%20Coal%20Growth%20Proj%202%20-%20Caval%20Ridge%20Mine/EIS/EIS/3-project-description.pdf |
| Whitehaven Queensland site visit, slides 18 and 33 | https://whitehavencoal.com.au/wp-content/uploads/2025/06/WHC_QLD_Site_Visit_Presentation.pdf |

Save these to 00_raw/fleet_documents. The National Pollutant Inventory files are done.
