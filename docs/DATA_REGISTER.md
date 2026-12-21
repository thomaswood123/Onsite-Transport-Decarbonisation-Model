# Onsite transport model: data register

Updated 22 Dec 2026. Data lives in the OneDrive model folder, never in git.

## Held

| ID | Dataset | File | Notes |
|---|---|---|---|
| D-01 | CER Safeguard baselines and emissions, 2024-25 | 00_raw/safeguard/cer_baselines_emissions_2024-25_extract.csv | 228 rows, 9 of the 23 published columns plus a site ID and a flag for smaller eligible sites. Copied from the CER website on 22 Dec 2026 and verified by checksum. Source: https://cer.gov.au/document/baselines-and-emissions-table-2024-25 |
| D-02 | Site baseline | 02_processed/site_baseline_2024-25.csv | Model output: diesel, fuel mix, confidence |
| D-03 | Site fleet evidence | 01_evidence/fleet_evidence.csv | 42 counts at 16 mines, each with date, level, basis and source link |
| D-04 | Company-level evidence | 01_evidence/portfolio_evidence.csv | 9 counts: Pilbara trucks, excavators and locomotives |
| D-05 | Mining contractors | 01_evidence/site_contractors.csv | 7 sites so far |
| D-06 | Site fleet estimate | 02_processed/site_fleet_2024-25.csv | Model output: low, central, high and evidence level by plant type |
| D-07 | Fleet calibration | 02_processed/fleet_calibration.csv | Truck rule and prediction error by mine |
| D-08 | National Pollutant Inventory facilities, reports and emissions | 00_raw/facilities.csv, reports.csv, emissions.csv | 4,583 facilities reporting in 2024-25. Downloaded by Tom, 22 Dec 2026 |
| D-09 | Recon SA2 extract, run 20261202, year 2025 | 00_raw/recon/recon_20261202_sa2_2025.csv | 2,454 SA2s. 2025 is interpolated between 2022 and 2026 |
| D-10 | Site master list | 02_processed/site_master_2024-25.csv | 4,432 sites with best diesel estimate, range, method, coordinates and SA2 |
| D-11 | CER to NPI matching table | 02_processed/cer_npi_crosswalk.csv | The join for KILN |
| D-12 | SA2 activity table | 02_processed/sa2_activity_2025.csv | Off-road diesel by sector, vehicles, kilometres, supermarket trips |
| D-13 | Network evidence | 01_evidence/network_evidence.csv | Supermarkets, parcels, waste, ports |
| D-14 | Off-road machine inventory | 01_evidence/offroad_machine_inventory.csv | 37 machine types; 2005 counts |
| D-15 | Literature checks | 01_evidence/literature_checks.csv | 11 published diesel figures, with sources |
| D-16 | State closure and NOx calibration | 02_processed/offroad_closure_by_state.csv, nox_calibration.csv | Checks |

## Evidence used

| ID | Source | Used for |
|---|---|---|
| E-01 | IEEFA coal appendix, April 2026: https://ieefa.org/sites/default/files/2026-05/APPENDIX_Fuel%20efficiency%20alone%20wont%20dig%20coalminers%20out%20of%20a%20deepening%20diesel%20hole_Apr26.pdf | Company diesel back-tests |
| E-02 | IEEFA briefing note, October 2026: https://ieefa.org/sites/default/files/2026-10/BN_Digging%20mining%20out%20of%20diesel%20dependence_OCT26.pdf | Diesel by commodity |
| E-03 | Climate Energy Finance, August 2025: http://climateenergyfinance.org/wp-content/uploads/2025/08/CEF_Transition-Tax-Incentive-Report-FINAL_20August2025.pdf | Rio Tinto and BHP Pilbara diesel |
| E-04 | Rio Tinto, Transitioning our diesel fleet: https://www.riotinto.com/-/media/content/documents/sustainability/climate-change/rt-transitioning-diesel-fleet.pdf | Global equipment counts: 700 haul trucks, 350 locomotives, 300 loaders, 250 dozers, 150 excavators, 100 graders |
| E-05 | Mining Technology, quoting GlobalData: https://www.mining-technology.com/features/mining-equipment-carrying-the-load/ | National plant ratios |
| E-06 | Mining Technology on autonomous trucks: https://www.mining-technology.com/analyst-comment/australia-autonomous-haul-trucks/ | Daunia 34, Goonyella Riverside 95, South Flank 42 |
| E-07 | IEEFA, Mining's diesel addiction: https://ieefa.org/articles/minings-diesel-addiction-burning-issue | About 1,500 BHP and Rio Tinto trucks in Australia |
| E-08 | CER fuel combustion guideline: https://cer.gov.au/document/estimating-emissions-and-energy-fuel-combustion-guideline | Off-road vehicles treated as stationary |
| E-10 | Energy Resource Insights, May 2026: https://www.energyresourceinsights.com/reports/260525-diesel-usage-in-australian-coal-mining.pdf | State fuel by sector, BHP diesel, project diesel |
| E-11 | Environment council non-road diesel inventory: https://nepc.gov.au/sites/default/files/2022-09/aq-rpt-non-road-diesel-engines-appendices-270510.pdf | Off-road machines |
| E-12 | NPI combustion engines manual: https://cwm.unitar.org/publications/publications/cbl/prtr/pdf/cat5/Australia_engines.pdf | NOx factors of 30 to 52 kg per kL by machine, above the 20 seen in reports |
| E-13 | ABS Energy Account 2024-25: https://www.abs.gov.au/statistics/industry/energy/energy-account-australia/latest-release | Energy use by owning industry |
| E-09 | CSIRO State of the Energy Transition, transport: https://www.csiro.au/-/media/Science-Connect/Futures/StateoftheEnergyTransition/SoETT_Technical-Report_Transport-vFINAL_update.pdf | Locomotive costs, to extract |

## Needed

| ID | Dataset | Purpose | Where | Status |
|---|---|---|---|---|
| R-01 | NPI facilities, reports, emissions | Coordinates, more sites, second diesel estimate | https://data.gov.au/data/dataset/npi | Done |
| R-14 | ABS Energy Account Table 4 | Road fuel by industry | docs/DOWNLOADS.md | To download |
| R-15 | ABS Counts of Australian Businesses, SA2 cube | Small business layer | docs/DOWNLOADS.md | To download |
| R-16 | OpenStreetMap Australia extract | Stores, distribution centres, roads | docs/DOWNLOADS.md; shared with SERVO R-02 | To download |
| R-17 | Vehicle census by postcode | Business vehicles | SERVO D-01 | Held; SERVO folder connected |
| R-18 | Overture Maps places | Business premises with coordinates | docs/DOWNLOADS.md | To download |
| R-19 | NSW development applications | Building sites | https://data.gov.au/data/dataset/nsw-online-da-data-api | To arrange |
| R-02 | CER facility tables for earlier years | Diesel trend by site | cer.gov.au | Gas split availability by year to check |
| R-03 | National Greenhouse Accounts Factors workbook | Confirm OT-001 | dcceew.gov.au | To download |
| R-04 | Mine production and waste moved, by mine | Activity check, growth | State statistics, company reports; Mudd dataset to 2021: https://www.nature.com/articles/s41597-023-02275-z | To find |
| R-05 | Mine life and approved end dates | Investment gate | Company reserves statements, state approvals | To find |
| R-06 | Planning document fleet lists | Vehicle counts | NSW Planning Portal, Queensland and WA assessment portals | To collect, 20 largest sites first |
| R-07 | Mine contractors by site | Who decides | Company and contractor reports | To find |
| R-08 | Equipment prices, hours, burn rates, lives | Costs and diesel balance | Manufacturer handbooks, CSIRO, state cost guides | To find |
| R-09 | Australian Energy Statistics, tables F and O | National totals | dcceew.gov.au | To download |
| R-10 | Fuel tax credit claims by entity | Cross-check of company diesel | ATO data on data.gov.au | To check |
| R-11 | Port and airport activity | Waves 2 and 4 | BITRE, Ports Australia | To find |
| R-12 | SA2 2021 boundaries, mesh blocks | Control totals | SERVO folder | Held |
| R-13 | KILN output table with NPI facility numbers | Shared ledger | Tom | Coverage confirmed as NPI sites; sample table requested |

Direct links for downloads are in the repository at docs/DOWNLOADS.md, and in the data folder.

## Access needed
Automated downloads need these hosts allowed by the organisation admin: cer.gov.au, data.gov.au, dcceew.gov.au, abs.gov.au, services.ga.gov.au. Several are already in SERVO request DEC-11. Otherwise, files can be saved by hand into 00_raw.
