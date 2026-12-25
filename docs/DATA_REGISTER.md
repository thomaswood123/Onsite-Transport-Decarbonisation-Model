# Onsite transport model: data register

Updated 25 Dec 2026. Data lives in the OneDrive model folder, never in git.

## Held

| ID | Dataset | File | Notes |
|---|---|---|---|
| D-01 | CER Safeguard baselines and emissions, 2024-25 | 00_raw/safeguard/cer_baselines_emissions_2024-25_extract.csv | 228 rows, 9 of the 23 published columns plus a site ID and a flag for smaller eligible sites. Copied from the CER website on 22 Dec 2026 and verified by checksum. Source: https://cer.gov.au/document/baselines-and-emissions-table-2024-25 |
| D-02 | Site baseline | 02_processed/site_baseline_2024-25.csv | Model output: diesel, fuel mix, confidence |
| D-03 | Site fleet evidence | 01_evidence/fleet_evidence.csv | 129 counts at 42 mines, and Rio Tinto's table for all its Pilbara mines. Each with date, level, basis and source link |
| D-04 | Company-level evidence | 01_evidence/portfolio_evidence.csv | 9 counts: Pilbara trucks, excavators and locomotives |
| D-05 | Mining contractors | 01_evidence/site_contractors.csv | 7 sites so far |
| D-06 | Site fleet estimate | 02_processed/site_fleet_2024-25.csv | Model output: low, central, high and evidence level by plant type |
| D-07 | Fleet calibration | 02_processed/fleet_calibration.csv | Truck rule and prediction error by mine |
| D-08 | National Pollutant Inventory facilities, reports and emissions | 00_raw/facilities.csv, reports.csv, emissions.csv | 4,583 facilities reporting in 2024-25. Downloaded by Tom, 22 Dec 2026 |
| D-09 | Recon SA2 extract, run 20261202, year 2025 | 00_raw/recon/recon_20261202_sa2_2025.csv | 2,454 SA2s. 2025 is interpolated between 2022 and 2026 |
| D-10 | Site master list | 02_processed/site_master_2024-25.csv | 4,432 sites with best diesel estimate, range, method, coordinates and SA2 |
| D-11 | CER to NPI matching table | 02_processed/cer_npi_crosswalk.csv | The join for KILN |
| D-12 | SA2 activity table | 02_processed/sa2_activity_2025.csv | Off-road diesel and road fuel by sector, vehicles, kilometres |
| D-13 | Network evidence | 01_evidence/network_evidence.csv | Supermarkets, parcels, waste, ports |
| D-14 | Off-road machine inventory | 01_evidence/offroad_machine_inventory.csv | 37 machine types; 2005 counts |
| D-15 | Literature checks | 01_evidence/literature_checks.csv | 11 published diesel figures, with sources |
| D-16 | State closure and NOx calibration | 02_processed/offroad_closure_by_state.csv, nox_calibration.csv | Checks |
| D-17 | OpenStreetMap Australia, 20 Dec 2026 | 00_raw/australia-261220.osm.pbf; extracts in 01_interim/osm | 317,375 places; 332,701 km of road. Open Database Licence: credit OpenStreetMap contributors. Publishing a derived database can require sharing it under the same licence, so take advice before releasing site tables |
| D-18 | ABS Energy Account 2024-25, Table 4 | 00_raw/46040DO0004.xlsx | Diesel, petrol and LPG by owning industry |
| D-19 | ABS Counts of Australian Businesses, June 2022 to June 2026 | 00_raw/8165DC08.xlsx, 8165DC02.xlsx | By SA2, industry and size. "ABS Energy Account Table 4.xlsx" is a second copy of 8165DC02 and can be deleted |
| D-20 | Distribution centres | 01_evidence/distribution_centres.csv | 32 sites with role, area served, location quality and source |
| D-21 | Store network | 02_processed/network_stores_2026, network_deliveries_2026, network_centres_2026 | Model output by store, by store and centre, and by centre |
| D-22 | Premises | 02_processed/premises_mapped_2026, premises_statistical_2026, premises_coverage_2026 | Model output. Parquet files |
| D-23 | KILN site register, 21 Dec 2026 | kiln_site_heat_electricity_2026-12-21.xlsx | 3,558 sites with heat and electricity. Supplied by Tom |
| D-24 | Dashboard tables | 03_outputs/dashboard | JSON files behind the dashboard |
| D-25 | Fleet evidence, other sites | 01_evidence/fleet_evidence_other.csv | 73 published counts at quarries, small and underground mines, ports, rail and road haulage, each with date, basis and link |
| D-26 | Vehicles worked out from diesel | 02_processed/site_vehicles_other_2024-25.csv, site_classes_2024-25.csv | Model output, with low, central and high. site_vehicles_model_only_2024-25.csv leaves published counts out, for testing |
| D-27 | Road vehicles by SA2 to 2051 | 02_processed/road_vehicles_sa2_to_2051.csv | Vehicle census 2026, grown with Recon |
| D-28 | Recon vehicles by SA2 and output by state and industry, run 20261202 | 00_raw/recon/recon_20261202_road_vehicles.csv, recon_20261202_output_by_state.csv | Growth only. Industry growth is in 02_processed/industry_growth_by_state.csv |
| D-29 | Overture Maps places, downloaded 22 Dec 2026 | 00_raw/overture/australia_places.parquet | 1,557,999 places. Credit the Overture Maps Foundation; take advice on licences before releasing site tables |
| D-30 | Overture checks | 02_processed/overture_confidence_check.csv, overture_home_counts_2026.csv, overture_left_out_2026.csv | Confirmation rate by score, and counts by area of places not listed |
| D-31 | Business fleet evidence | 01_evidence/business_fleet_evidence.csv | 23 published figures on business vehicles, each with date, use and link |
| D-32 | Vehicles by business premises | 02_processed/business_vehicles_2026.parquet | Model output: eight vehicle types at 699,333 premises. Companion files hold small areas, home-based totals, kinds of business, districts and checks |
| D-33 | Input register | 01_evidence/input_register.csv | 149 inputs with first and second source, kind of source, result and effect |
| D-34 | Transport moves and archetypes | 02_processed/transport_moves_2026.csv, transport_archetypes_2026.csv | Model output: vehicles, distance, weight and fuel |
| D-35 | Pilot results | Retired 23 Dec 2026 | Replaced by D-37 |
| D-36 | Published mining figures used as tests | 01_evidence/mining_checks.csv | 18 national, company and machine figures |
| D-37 | All large mines | 02_processed/mines_years.csv, mines_sites.csv, mines_cases.csv, mines_refine.csv, mines_narrowed.csv, mines_groups.csv, mines_checks.csv | Model output for 92 mines under 12 cases. mines_cases holds the business case for converting each mine |
| D-38 | Paths to 2050 | 02_processed/paths_national.csv, paths_ranges.csv, paths_scorecard.csv, paths_costs.csv, paths_tests.csv, paths_trolley.csv, paths_sites.parquet | Model output: 22 groups and 1,033 sites under eight policy runs, and eleven one-change tests |
| D-39 | Shared site ledger, Onsite and KILN rows | 02_processed/site_ledger.parquet | For SERVO and KILN. Fields as in METHOD section 7 |
| D-40 | Business vehicles by SA2 to 2050 | 02_processed/paths_areas.parquet | For SERVO. Eight vehicle types, with electric, swap, hybrid and hydrogen counts and charging |
| D-41 | Outside projections used as tests | 01_evidence/path_checks.csv | Nine figures from DCCEEW, CSIRO, an Australian university model, Deloitte and Australia's December 2026 report to the UN. Grattan's were removed on 24 Dec 2026 |
| D-42 | SERVO national results, 22 Dec 2026 (v4) | 00_raw/servo/national_classes_2026-12-22.parquet, national_years_2026-12-22.parquet | Copied from the SERVO folder. Electric share of truck kilometres by class, and public cost, for 24 scenarios |
| D-43 | Site closures | 02_processed/site_closures.csv | Model output: end dates and chance of being open for every mine and coal power station |
| D-44 | Limit and power tests by year | 02_processed/limit_test.csv, power_test.csv | Model output: vehicles and KILN against reported emissions and current power |
| D-45 | Net zero package and corrections | 02_processed/paths_net_zero.csv, paths_without.csv, paths_fixes.csv, paths_why.csv, paths_held.csv | Model output: each step, each step left out, each correction, and the reasons fuel is left in 2050 |
| D-46 | SERVO rerun, 24 Dec 2026 | 00_raw/servo/national_classes.parquet, national_years.parquet | Run on a copy of SERVO with new truck prices and ages, 8 scenarios. Tom's run is kept as national_*_2026-12-22.parquet |
| D-47 | What each company needs to do | 03_outputs/dashboard/co_totals.json, co_assets.json, co_machines.json | Model output: step, year, machines, power, fuel and cost by site and company |
| D-48 | Emissions by kind of work at each site; mine conversion years | 02_processed/paths_site_moves.parquet, mines_starts.csv | Model output for current settings and the net zero package |
| D-49 | Power, contract, haulage and emission project facts by site | 01_evidence/site_energy_evidence.csv | 1,106 rows at 129 sites, each with a link, status and confidence. Shared stations and farms repeat, so do not add rows |
| D-50 | Power supply at each site, in brief | 01_evidence/site_power.csv | 76 sites. Wind and solar shares marked as judgement in the notes are Claude's |
| D-51 | Diesel burnt in generators | 01_evidence/fixed_diesel.csv | Five sites |
| D-52 | Haul truck payload | 01_evidence/truck_size.csv | 17 large mines |
| D-53 | Abatement cost by site and option | 02_processed/macc_options.csv, macc_steps.csv, macc_power.csv, macc_tests.csv | Model output for 2030, 2035 and 2040 at $1.85 a litre |
| D-54 | Abatement cost for every year | 02_processed/macc_steps.parquet, macc_ways.parquet, macc_outlook.csv, macc_company.csv | Model output, 2026 to 2050, two diesel prices, with the company that runs each site |
| D-56 | Renewable diesel price that would justify electrifying | 02_processed/macc_parity.csv | Model output by site, year and whose cost |
| D-55 | What each cost correction did | 01_evidence/macc_changes.csv | Seven rows, version 1.8 to 1.9 |
| D-57 | Renewable diesel price, sources and users by year | 02_processed/macc_fuel.csv | Model output, 2026 to 2050, with a low and high case |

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
| E-14 | ABS Survey of Motor Vehicle Use, 2020: https://abs.gov.au/statistics/industry/tourism-and-transport/survey-motor-vehicle-use-australia/latest-release | Truck fuel rates |
| E-15 | Coles Redbank and Kemps Creek releases; minister's speech at Woolworths Moorebank: https://minister.infrastructure.gov.au/c-king/speech/address-woolworths-distribution-centre-opening-moorebank-intermodal-sydney | Stores per centre |
| E-09 | CSIRO State of the Energy Transition, transport: https://www.csiro.au/-/media/Science-Connect/Futures/StateoftheEnergyTransition/SoETT_Technical-Report_Transport-vFINAL_update.pdf | Locomotive costs, to extract |
| E-16 | Grattan Institute, Fuelling the future, November 2026: https://grattan.edu.au/wp-content/uploads/2026/11/Grattan-Institute-report-2026-fuelling-the-future.pdf | Fuel tax credit cap, electric truck prices, outside check on mining |
| E-17 | ITK Services, Pilbara electrification: https://itkservices3.com/pilbara/ and https://itkservices3.com/posts/twiggy | Haul truck prices, energy, charging |
| E-18 | BHP decarbonisation briefing, 2026: https://www.sec.gov/Archives/edgar/data/0000811809/000119312526392490/d150671d6k.htm | Hours lost to charging, timing |
| E-19 | ABC report of BHP papers, May 2026: https://www.abc.net.au/news/2026-05-25/bhp-leaked-documents-climate-emissions-cuts-delay-electric-truck/106706762 | Jimblebar truck purchase |
| E-20 | GlobalData machine counts, 2024: https://finance.yahoo.com/news/mining-equipment-carrying-load-073620849.html | Trucks, dozers, excavators, graders and loaders at surface mines |
| E-21 | Fuel tax credit claims, 2024-25, Tax Office data as reported by Grattan and the press | Mine diesel, company diesel. The Tax Office files themselves are still to be downloaded |
| E-22 | Bengalla noise management plan, 2023: https://newhopegroup.com.au/wp-content/uploads/2023/08/230727-Bengalla-Noise-Management-Plan-1.pdf | Fleet of 53 haul trucks |
| E-23 | NSW Government submission on post-mining land use, May 2024 | Closure dates, and consent end dates from Appendix B as at May 2024 |
| E-24 | Geoscience Australia, 2026 preliminary | Reserve and resource life by mineral |
| E-25 | GenCost 2026, and south west WA user prices | Electricity prices |
| E-26 | CSIRO for AEMO, electric vehicle projections 2026: https://www.aemo.com.au/-/media/files/major-publications/isp/2027/csiro-electric-vehicle-projections.pdf | Outside check on cars and hydrogen |
| E-27 | NSW Government fleet guides, August 2026: https://www.energy.nsw.gov.au/sites/default/files/2026-08/DCCEEW-Electric-medium-duty-trucks_0.pdf | Electric truck and van costs |
| E-28 | University model of truck uptake, 2026: https://arxiv.org/pdf/2610.41042 | Outside check on trucks |
| E-29 | Prices for buses, machines, tractors, locomotives, hydrogen and renewable diesel | Links are in the input register |
| E-30 | Treasury net zero modelling, 2025: https://treasury.gov.au/sites/default/files/2025-11/p2025-700922.pdf | Fast coal path |
| E-31 | Australia's emissions projections 2024 and 2025: https://www.dcceew.gov.au/sites/default/files/documents/australias-emissions-projections-2024.pdf | Slow coal path. Read from search extracts; the 2025 file did not open |
| E-32 | Resources and Energy Quarterly, September 2026: https://www.industry.gov.au/sites/default/files/2026-10/resources-and-energy-quarterly-september-2026.pdf | Export earnings by mineral |
| E-33 | Grattan chart data and method note, 2026 | Truck kilometres by distance from base, truck life, hybrid fuel use, coal diesel. Held in the SERVO folder |
| E-34 | Hybrid haul truck trials: https://magazine.cim.org/en/news/2026/hybrid-truck-deployed-at-caserones-mine/ | Fuel saved |
| E-35 | Battery swap studies and Janus Electric: https://medatech.ca/fast-charging-beats-battery-swapping-for-underground-electric-haul-trucks/ | Swap cost against fast charging |
| E-36 | Queensland Department of Resources emails on coal mine lives, January 2022, released under right to information: https://www.daf.qld.gov.au/__data/assets/pdf_file/0007/1736881/21-469d.pdf | 12 mines with plans past 2050 |
| E-37 | Mine end dates from the WA EPA, Newmont, Rio Tinto, Hancock, Whitehaven and Global Energy Monitor, listed by mine in config/closures.yaml | Closing dates |
| E-38 | Macassa mine, Canada: https://store.cim.org/en/ventilation-strategy-related-to-battery-equipment-at-macassa-mine | Underground fleets can change gradually |
| E-39 | Austroads AP-R637-21 (2021) | Age of trucks and distance by age |
| E-40 | CSIRO for AEMO, electric vehicle projections 2026: https://www.aemo.com.au/-/media/files/major-publications/isp/2027/csiro-electric-vehicle-projections.pdf | Long run truck sales, fleet life, what the efficiency standard covers |
| E-41 | Australian heavy vehicle study, preprint: https://arxiv.org/abs/2610.41042 | Truck prices, uptake and policy mixes. Not yet peer reviewed |
| E-42 | Liebherr and Fortescue releases, September 2024 | Order of 475 battery machines, US$2.8 billion |
| E-43 | CSIRO, low carbon liquid fuel industry (2025) | Fuel that could be made here by 2050 |
| E-44 | Imperial College and Komatsu, Journal of Cleaner Production, 2026 | Cost of battery haul fleets. Abstract only |
| E-45 | Mine lives, owners and operators | 169 sites, 75 with a date and 121 with an owner: 01_evidence/mine_life_evidence.csv, with links |
| E-46 | Company plans | 177 public statements by 29 companies: 01_evidence/company_plans.csv, with links |
| E-47 | NSW Environment Protection Authority, coal mine diesel study, 2014: https://www.epa.nsw.gov.au/sites/default/files/140075coalminestudy.pdf | Diesel by machine at 58 coal mines in 2012 (Tables 7-10 and 7-27) |
| E-48 | Australia's report to the UN, December 2026: https://unfccc.int/sites/default/files/resource/Australias%20BTR2NC9%20FINAL%20DEC%2021122026.pdf | Mining and truck emissions to 2040 |
| E-49 | ACCC weekly fuel reports and BP terminal gate prices, 2026 | Diesel before, during and after the 2026 price shock |
| E-50 | Bulga 2024 review, Warkworth 2020 plan, Fortescue 2026 report, Foxleigh owner's slides (August 2026), Wilpinjong technical report | Whole truck fleets, each read twice |
| E-51 | Rio Tinto Pilbara technical report, October 2021, Table 13:3 | 454 haul trucks and the mix of other machines |
| E-52 | ABC News, 3 August 2026: https://www.abc.net.au/news/2026-08-03/goldfields-esperance-and-mid-west-wa-local-news-briefing/106989732 | Super Pit, 63 trucks and life to 2050 |
| E-53 | Clean Energy Regulator list of accredited power stations: https://cer.gov.au/document/historical-accredited-power-stations-and-projects | Wind, solar and mine gas stations at sites |
| E-54 | National Greenhouse Accounts Factors 2026, and DCCEEW emissions projections 2025 as quoted by Santos for Roma phase 8B | Emissions from grid power |
| E-55 | Energy ministers' value of emissions reduction, through the Australian Energy Market Commission | Line on the cost curve |
| E-56 | California Air Resources Board, cargo handling technology assessment, September 2026: https://ww2.arb.ca.gov/sites/default/files/2026-09/FINAL%202025%20CHE%20TECHNOLOGY%20ASSESSMENT.pdf | Electric against diesel prices for loaders, forklifts, reach stackers and yard tractors (Tables 16 to 22) |
| E-57 | CSIRO, draft GenCost 2026-27, December 2026: https://www.csiro.au/-/media/Energy/GenCost-2026-27-Draft/GenCost2026-27ConsultationDraft_202612.txt | Battery price path to 2050 (Tables B.4 to B.6) |
| E-58 | BloombergNEF battery price survey, December 2026, through trade press | Pack prices up 5% in 2026; US$207 a kWh for heavy vehicles outside China |
| E-59 | Fortescue, battery locomotives, February 2026: https://www.fortescue.com/articles/fortescue-marks-real-zero-milestone-with-battery-electric-locomotives-commissioning | 14.5 MWh a locomotive |
| E-60 | BluVein, lessons report to ARENA, March 2026: https://arena.gov.au/assets/2026/03/20260317-BlueVein-Electric-Heavy-Haulage-Lessons-Learnt-Report.pdf | Check on hybrid saving (about 17%) and diesel price ($1.18 to $1.20 a litre). A vendor's own figures |
| E-61 | Taylor, Energy Policy, 2012: https://doi.org/10.1016/j.enpol.2012.05.071 | Why negative costs a tonne cannot be ranked |
| E-62 | CEFC and Deloitte, Refined Ambitions, July 2025: https://www.cefc.com.au/media/jh3gvm14/refined-ambitions-exploring-australia-s-low-carbon-liquid-fuel-potential.pdf and appendices https://www.cefc.com.au/media/al5jcrgp/refined-ambitions-appendices.pdf | Cost and volume of clean fuel by feedstock, demand by scenario (OT-056 to OT-058). Costs are printed on the charts; volumes and demand were measured off them |

## Needed

| ID | Dataset | Purpose | Where | Status |
|---|---|---|---|---|
| R-01 | NPI facilities, reports, emissions | Coordinates, more sites, second diesel estimate | https://data.gov.au/data/dataset/npi | Done |
| R-17 | Vehicle census by postcode | Business vehicles | SERVO D-01 | Held; SERVO folder connected |
| R-18 | Overture Maps places | Industrial and trade premises the map lacks | docs/DOWNLOADS.md | Done, see D-29 |
| R-19 | NSW development applications | Building sites | https://data.gov.au/data/dataset/nsw-online-da-data-api | To arrange |
| R-02 | CER facility tables for earlier years | Diesel trend by site | cer.gov.au | Gas split availability by year to check |
| R-03 | National Greenhouse Accounts Factors workbook | Confirm OT-001 | dcceew.gov.au | To download |
| R-04 | Mine production and waste moved, by mine | Activity check, growth | State statistics, company reports; Mudd dataset to 2021: https://www.nature.com/articles/s41597-023-02275-z | To find |
| R-05 | Mine life and approved end dates | Investment gate | Company reserves statements, state approvals | To find |
| R-06 | Planning document fleet lists | Vehicle counts | NSW Planning Portal, Queensland and WA assessment portals | To collect, 20 largest sites first |
| R-07 | Mine contractors by site | Who decides | Company and contractor reports | To find |
| R-08 | Equipment prices, hours, burn rates, lives | Costs and diesel balance | Manufacturer handbooks, CSIRO, state cost guides | Haul trucks and prime movers held, mostly estimates. Truck ages by mine still needed |
| R-09 | Australian Energy Statistics, tables F and O | National totals | dcceew.gov.au | To download |
| R-10 | Fuel tax credit claims by entity | Cross-check of company diesel | ATO data on data.gov.au | To check |
| R-11 | Port and airport activity | Waves 2 and 4 | BITRE, Ports Australia | To find |
| R-12 | SA2 2021 boundaries, mesh blocks | Control totals | SERVO folder | Held |
| R-13 | KILN fuel or emissions by site | Proper emissions limit test | Tom | Closed: KILN cannot export it. Heat and electricity held |
| R-20 | Mine type for each inventory mine: open cut, underground or both | Decides which vehicles a site gets | Tom to review the lists in config/fleet_rules.yaml | To review |
| R-22 | Fleet counts for the largest operators, such as freight, bus, waste, utilities and government | The model has too few very large fleets | Company and agency reports | To find |
| R-23 | Split of articulated trucks between local and interstate work | The long-haul archetype mixes the two | SERVO freight routes | Done with ABS shares in Grattan's note |
| R-24 | Truck ages or purchase years by mine | Causes about 2% of the uncertainty at a single mine | Miners, Parker Bay database (paid), dealer and contractor announcements | To find |
| R-25 | End date of each mine plan and consent | Causes 62% of the uncertainty at a single mine, the most of any input | Queensland approvals, WA closure plans, company reserve statements | 72 of 92 large mines held. Gaps are in R-40 and R-41 |
| R-26 | Prices of a 220 to 240 tonne diesel truck and its battery version | Cause about 14% of the national uncertainty | Dealer quote or Costmine handbook (paid) | To find |
| R-27 | Delivered power price at mines | Causes about 4% of the national uncertainty | Power agreements, connection quotes | To find |
| R-28 | Diesel by machine type at a few mines | Sets how much diesel is haulage | NSW annual reviews and greenhouse plans | To find |
| R-29 | Parent company of each mine | The credit cap works by company | Company filings | Done, see E-45 |
| R-30 | Spread of yearly distance within each truck group | One average vehicle hides the trucks that switch first | SERVO freight routes, telematics summaries, ABS vehicle use survey | Split in thirds by judgement; real data still to find |
| R-31 | Cost of a trolley line per kilometre | Brings trolley into the paths | Feasibility studies, ABB, mine trials | To find |
| R-32 | Fuel used by dozers, excavators and generators at mines | Mine support is the largest single group today | NSW annual reviews, miners' fuel systems | To find |
| R-33 | Days of whole-mine output lost when a site converts | No public figure was found, and it decides whether most mines convert | Miners who have run a trial, equipment suppliers | To ask |
| R-34 | Yearly heat and power paths from KILN | KILN rows are held flat | Tom | To ask |
| R-35 | Advisian, mining energy technology study for DCCEEW: https://www.dcceew.gov.au/sites/default/files/documents/stationary-energy-excluding-electricity-mining-energy-technology-efficiency-opportunities-advisian.pdf | Splits mine diesel by machine and lists options. Would replace judgement on mine support machines | Tom to download; it would not open here | To get |
| R-36 | Australia's emissions projections 2026, report, data tables and method, DCCEEW: https://www.dcceew.gov.au/climate-change/publications/australias-emissions-projections-2026 | Checks the mining path, which falls faster than this model, and electric truck uptake | Tom to download | To get |
| R-37 | SERVO rerun with the new truck prices | Long trips are the largest source left in 2050 | Done on a copy, 24 Dec 2026 | Tom to review |
| R-38 | Long run diesel price path | Diesel is held flat near today's price | International Energy Agency and AEMO oil paths found; both near 2025 prices | Tom to choose |
| R-39 | Pilbara power price from the regulator | The one high-effect input still resting on a consultant | Searched twice, not found. A Clean Energy Finance Corporation report gives a rough A$220 | Still open |
| R-40 | Life of each Rio Tinto Pilbara mine | Hope Downs, Tom Price, Marandoo, Paraburdoo and Gudai-Darri still use the iron ore average | Only group reserves are published | To ask |
| R-41 | Queensland closure plans for Jellinbah, Foxleigh, Baralaba, Kestrel, Drake, Jax, Byerwen, Callide and Blair Athol | No end date found | Queensland public register, by hand | To get |
| R-42 | Fleet lists for BHP, Rio Tinto and the large Queensland coal mines | 51 large mines still use the rule | See docs/DOWNLOADS.md, priority 1 | To get |
| R-43 | Diesel burnt for power at Weipa, Gove, Groote Eylandt, Onslow and Binduli | Their machines are probably overstated | Company reports, NT and WA licences | To find |
| R-44 | Electricity at Iron Bridge, Gruyere, Pilgangoora, Gudai-Darri, Ravensworth, Boddington, Weipa, Gove and Groote Eylandt | KILN looks too low | KILN owner | To ask |
| R-45 | Grid emission factors by state to 2040, Appendix D of the emissions projections | Four grids rest on judgement | https://www.dcceew.gov.au/sites/default/files/documents/australias-emissions-projections-2025.pdf | To get |
| R-46 | Price of electric excavators, battery loaders and battery locomotives against diesel | No price was found, so the curve uses judgement | Dealer quotes | To ask |
| R-47 | Prices of electric cargo machines, battery locomotives and underground trucks, full tables | Set the added price of battery machines | docs/DOWNLOADS.md, first section | To get |
| R-48 | How fast battery haul trucks will get cheaper | Decides whether large mines convert by themselves | Maker quotes for later delivery | To ask |
| R-49 | Delivered price of renewable diesel at an Australian site, and the renewable diesel supply curve behind CEFC figure 32 | Sets the step from plant to site, and removes the use of jet fuel costs | A fuel supplier's quote; CEFC or Deloitte | To ask |
| R-21 | Fleet counts at factories, waste sites and feedlots | None held, so those rules are untested | Company sources | To find |

Direct links for downloads are in the repository at docs/DOWNLOADS.md, and in the data folder.

## Access needed
Automated downloads need these hosts allowed by the organisation admin: cer.gov.au, data.gov.au, dcceew.gov.au, abs.gov.au, services.ga.gov.au. Several are already in SERVO request DEC-11. Otherwise, files can be saved by hand into 00_raw.
