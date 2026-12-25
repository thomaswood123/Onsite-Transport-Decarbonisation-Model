# Onsite transport model: method

Version 2.0, 25 Dec 2026. Approach agreed by Tom on 22 Dec 2026. Owner: Tom Wood. Built with Claude.
Material changes are recorded in DECISION_LOG.md.

## 1. What the model answers

1. What onsite vehicles and mobile plant does each site have, by type, and how much fuel do they use?
2. When and how does each group of assets decarbonise, and what stops it happening sooner?
3. How much do specific policy changes shift that, and at what public cost per tonne?
4. What electricity, fuel and freight demand does this hand to SERVO and KILN, without the three models together claiming more emissions than a site has?

**Scope (agreed 22 Dec 2026).** Start with Safeguard facilities, then expand towards all businesses. Assets covered: mobile plant, site light vehicles and buses, private rail and ore haulage, and diesel generators and pumps. Technology options include hydrogen. Public data only.

## 2. Main finding so far: published gas data reveals site diesel use

The Clean Energy Regulator (CER) publishes CO2, methane and nitrous oxide separately for each facility. Each fuel has a different ratio of the three, so diesel use can be estimated site by site. Nobody publishes this figure directly for most sites.

| Fuel (kg CO2-e per GJ) | CO2 | CH4 | N2O |
|---|---|---|---|
| Off-road diesel | 69.9 | 0.1 | 0.2 |
| Rail and heavy road diesel | 69.9 | 0.1 | 0.4 |
| Light road diesel | 69.9 | 0.01 | 0.5 |
| Natural gas | 51.4 | 0.1 | 0.03 |

The CER guideline treats vehicles not registered for road use as stationary energy, so haul trucks fall in the first row. So do diesel generators and pumps, which means the method gives total off-road diesel, not trucks alone.

- **Metal mines, rail and road freight:** solve all three gases for the fuel mix, using the simplest mix that fits within 3%.
- **Open-cut coal:** use N2O only, because fugitive gas distorts CH4 and CO2.
- **Underground coal:** not reliable, because N2O from flaring and gas engines can look like diesel. These now use the inventory method below.
- **Refineries, smelters, gas plants, ports and airports:** not suitable, because process fuels dominate. These need the bottom-up method in section 3.

### Back-tests

| Test | This method, 2024-25 | Published | Gap |
|---|---|---|---|
| BHP Mitsubishi Alliance, 4 mines | 600 ML | 595 ML (IEEFA estimate) | +1% |
| Stanmore, 3 mines | 199 ML | 196 ML (IEEFA estimate) | +2% |
| Rio Tinto Pilbara mines and rail | 925 ML | 849 ML in 2023-24 (Climate Energy Finance estimate) | +9%, different year |
| Open-cut coal, 48 facilities | 3,701 ML | 3,970 ML for all coal mining (IEEFA) | Consistent, narrower coverage |

The published figures are analysts' estimates, not metered data, and may share inputs with the CER data. They are a strong consistency check, not proof.

More checks, including planning documents, are in 02_processed/literature_checks.csv. Actual-use figures sit within 10%. Planning documents for Hunter Valley Operations, Mount Thorley Warkworth and Mount Pleasant show 32% to 46% more diesel than this method, but they describe full production.

### A second method: nitrogen oxides in the pollutant inventory

Mobile diesel plant reports nitrogen oxides (NOx) to the National Pollutant Inventory (NPI) as a fugitive emission. At 81 mines where the CER method already gives diesel, the median is 20.4 tonnes of NOx per ML. The ratio of fine particles to NOx screens out other sources.

- Against the CER method, the median error is 13%, and 64% of mines fall within 25%.
- Mines form two clusters, near 20 and near 38 tonnes per ML, probably because they use different reporting factors. The range used is 14.8 to 37.1, so a single small site can be out by close to half.
- A site outside the Safeguard Mechanism emits under 100,000 t, so its diesel is capped at 37 ML. The cap applied at two sites.
- The CER method is used where both exist.

### First-pass result, 2024-25

Usable estimates exist for 107 of 228 listed facilities: 98 mines, 6 rail operators and 3 road freight operators. Together they burn about 6,700 ML of off-road diesel and 1,400 ML of rail and road diesel. That is about 21.9 Mt CO2-e, or 16% of emissions across the listed facilities.

The CER file lists 228 rows: 209 covered facilities by our count of its notes, plus 19 smaller "eligible" ones. The CER states 208 covered facilities, so one row needs checking. Telfer appears twice because it changed owner.

## 3. Estimating the fleet at each site

Four levels of evidence, best first. Each vehicle count stores its level, source link, date and a low, central and high value.

| Level | Source | Notes |
|---|---|---|
| A. Stated | Company reports, ASX releases, contractor and manufacturer announcements | Best for haul trucks and locomotives. Record the date, as fleets change |
| B. Planning documents | Noise, air quality and greenhouse chapters of environmental assessments and mine modifications | Often list the planned fleet by type and year. Likely the richest untapped source, especially in NSW and Queensland |
| C. Observed | Satellite imagery counts of parked and working trucks | Check for the largest sites; a snapshot, not a fleet total |
| D. Modelled | Diesel balance and activity ratios | Fills every remaining gap |

**Diesel balance (level D).** For each site, the fleet must burn the fuel the site burns:

    sum over types ( units x hours per year x litres per hour ) + generators + pumps = off-road diesel

The step below, "Turning diesel into vehicles at every site", is a first version of this. A later build should give hours and burn rates by equipment class, and flag any site where the balance cannot close.

**Activity cross-check.** Material moved (ore plus waste), haul distance and strip ratio should imply a similar truck count.

**Open-cut Safeguard mines: the tested rule.** Evidence is used where it exists. Elsewhere, a rule of one haul truck per 1.65 ML of off-road site diesel applies, range 1.30 to 2.07.

The rule is calibrated on 13 mines with whole-fleet counts (11 stated, two from planning documents): Roy Hill, Hunter Valley, Boggabri, Mt Arthur, Blackwater, Daunia, Newmont Boddington, Bengalla, Bulga, Solomon, Foxleigh, Fimiston, Wilpinjong. Predicting each mine from the others gives errors between -23% and +27%. There have been two blind tests. At the Super Pit the rule gave 61 trucks before the company's figure of 63 was found. At Bengalla it gave 41 (34 to 54) before its plan for 53 was found.

**Other machines** now use two sets of ratios, because metal and coal mines differ.

| Machines for each haul truck | Coal: 11 mines | Metal: all Rio Tinto Pilbara mines, and Boddington |
|---|---|---|
| Dozers | 0.40 | 0.30 |
| Excavators | 0.16 | 0.20 |
| Graders | 0.12 | 0.16 |
| Water carts | 0.11 | 0.15 |
| Drills | 0.10 | 0.24 |
| Wheel loaders | 0.06 | 0.10 |

Until version 1.7 three NSW coal mines set the mix everywhere. Seven of the 11 coal mines are plans. Rio Tinto's drills include 40 support drills.

**Diesel burnt for power.** Where a source gives it, the share of diesel used by generators is taken off before trucks are counted: Roy Hill 7%, Weipa 14%, Sanjiv Ridge 16%, Worsley's refinery 22% and Atlas-Campaspe 50% (01_evidence/fixed_diesel.csv). That fuel is now in the fixed plant group.

**Truck size** is known at 17 large mines, from 91 to 262 tonnes. Prices of trucks, hybrid kits and chargers follow payload there. The truck count itself does not use size.

| Open-cut Safeguard mines (92) | Low | Central | High |
|---|---|---|---|
| Haul trucks | 3,262 | 3,954 | 4,865 |
| Dozers | 888 | 1,423 | 2,174 |
| Drills | 397 | 651 | 1,022 |
| Excavators and shovels | 442 | 699 | 1,064 |
| Graders | 329 | 533 | 837 |
| Water carts | 311 | 502 | 779 |
| Wheel loaders | 186 | 311 | 487 |
| Service trucks | 142 | 248 | 383 |

Lows and highs are summed across sites, so the true national range is narrower.

**Evidence coverage.** Of the 92 entries, 41 have direct truck evidence (was 30): 24 counts or plans (was 14) and 17 stated minimums. The other 51 are modelled. Telfer changed owner, so it is two entries and its count is split by diesel use.

**Independent checks, not used in the calibration**

| Group | Modelled trucks | Published |
|---|---|---|
| Rio Tinto Pilbara, 10 facilities, plus 2 smaller ones | 401, plus about 26 | 454 across all mines, October 2021 |
| BHP Pilbara, 4 facilities | 284 | 220 or 300 in the same article, October 2022 |
| Fortescue, 5 facilities | 340 | More than 300 battery replacements planned by 2030 |

**Checks against new public data (December 2026).** The full list is in 01_evidence/mining_checks.csv and on the Reconciliation tab.

| Item | Model | Published | Source |
|---|---|---|---|
| Mine diesel | 8,143 ML | About 9,100 ML | Fuel tax credits claimed, 2024-25 |
| Mine diesel | 8,143 ML | 8,052 ML | Grattan, 2025 |
| BHP diesel | 1,282 ML | 1,229 ML | Fuel tax credits claimed |
| Fortescue and Yancoal diesel | 1,066 ML | 1,079 ML | Fuel tax credits claimed |
| Rio Tinto diesel | 1,076 ML | 836 ML | Fuel tax credits claimed. The model counts joint ventures in full |
| Trucks at surface mines, water trucks included | 5,835 (was 5,673) | 5,994 | GlobalData, 2024 |
| Dozers | 1,899 | 1,956 | GlobalData |
| Excavators and shovels | 913 (was 881) | 1,111 | GlobalData |
| Graders | 686 (was 565) | 868 | GlobalData. The model looks low |
| Wheel loaders | 570 (was 491) | 747 | GlobalData. The model looks low |

BHP also states about 500 ML of diesel a year at its Pilbara mines and 190 ML in rail. The gas method gives 511 ML and 203 ML for 2024-25.

**Known weaknesses**
- Counts range from 2018 to 2026, but diesel is for 2024-25.
- Truck size does not change the count. A 90 t and a 360 t truck count the same.
- Ratios for other machines at metal mines rest on one company's 2021 table and one gold mine's plan. Real mines differ a lot: dozers for each truck run from 0.30 at Caval Ridge to 0.93 at Isaac Plains.
- Some counts are plans for later years (Caval Ridge 2030, Daunia 2028) or repeat an older study (Bengalla, from 2013).
- Weipa, Gove, Groote Eylandt, Onslow and Binduli also burn diesel for power. How much is not known, so their machines are probably overstated.
- Electric shovels and draglines are not in the counts for every site.
- Light vehicles, buses, lighting towers, generators and pumps have no usable evidence yet and are not estimated.

### Turning diesel into vehicles at every site

Every other named site with a diesel estimate now has modelled vehicles: 20,545 at 853 sites. With open cuts and stores, the model holds 31,523 vehicles at 975 sites. About 19% (was 14%) come from published counts or planning documents. About 54% are **indicative**: worked out from diesel with rules that have had little testing.

| Site type | Sites | Vehicles | How diesel becomes vehicles |
|---|---|---|---|
| Other open-cut mines | 146 | 2,709 | Diesel per haul truck rises with mine size, from 0.23 ML at Gunlake Quarry to 1.46 ML at Tarrawonga, then stops at the tested 1.65 ML. Support plant uses ratios from Rix's Creek, Cowal and Tarrawonga |
| Quarries | 209 | 2,967 | Same truck curve. Support ratios from Gunlake and Pacific Blue Metal |
| Underground metal mines | 37 | 3,455 | In proportion to Tanami: 22 trucks, 10 loaders, 8 drills and 150 support vehicles |
| Underground coal mines | 21 | 1,956 | 89 vehicles at one Queensland mine, scaled by diesel, kept between 20 and 130 |
| Mines with both | 6 | 554 | Diesel split evenly between the two methods |
| Factories, waste, bulk ports, feedlots, airports | 418 | 6,124 | Fuel shares by machine, divided by yearly fuel per machine. The shares are judgement |
| Container terminals | 10 | 313 | Published straddle carrier counts, otherwise 54 kL per carrier |
| Rail and road fleets | 6 | 2,482 | Published fleet counts |

- Published counts replace the model. A published minimum can only raise it.
- 87 sites burning 213 ML get no vehicles. They are power stations, oilfields, ferries, hospitals and similar, where generators, drilling rigs or ships are more likely. Cape Lambert and Dampier ports are also held back, because their diesel looks too large for port machines.
- Refinery diesel at Worsley, Pinjarra, Wagerup and Gove is treated as bauxite mining.
- All rules are in config/fleet_rules.yaml.

**Tests against published fleets**

| Site | Type | Published | From diesel | Fair test? |
|---|---|---|---|---|
| Cowal | Haul trucks | 14 | 13 | Yes |
| Cowal | Underground trucks | 12 | 15 | Yes |
| Rix's Creek | Haul trucks | 39 | 21 | Yes. Its diesel is capped at 37 ML |
| Koolan Island | Haul trucks | 9 | 18 | Yes |
| Jundee | Underground trucks | 7 | 28 | No, the count is old and partial |
| Flinders Adelaide | Straddle carriers | 22 | 57 | No, used to build the rule |

Treat an indicative count at one site as right to within a factor of two at best. Totals across many sites should be better, but nothing yet tests them.

**Weakest points**
- The list of underground and mixed mines comes from general knowledge and needs review. A wrong entry changes the whole fleet at that site.
- Underground metal fleets rest on one mine and underground coal on another.
- No factory, waste site or feedlot has a published count to test against.
- Small-site diesel comes from nitrogen oxides and can itself be out by close to half.

## 4. From named sites to every level of activity

The aim is that every litre of transport and mobile plant fuel in Australia sits in exactly one of four layers, and the layers add to national statistics.

| Layer | What it holds | Status |
|---|---|---|
| 1. Named sites | Safeguard and NPI facilities | Built: 4,432 sites, 1,025 with a diesel estimate |
| 2. Named networks | Supermarkets, parcels, waste, fuel, concrete, buses | Built for 2,174 Woolworths, Coles and BIG W stores |
| 3. All other business premises | Each shop, depot, factory, farm and building site | 699,333 places mapped, 251,567 placed statistically; vehicles assigned, fuel by site not yet |
| 4. Households | Cars and light commercials | Vehicle census, grown with Recon |

### Road vehicles: census for the count, Recon for growth

Agreed by Tom on 22 Dec 2026. The 2026 vehicle census by postcode sets the count. It is spread to SA2s with SERVO's weights: heavy vehicles by where they are garaged, light vehicles by mesh block. Each SA2 then grows at Recon's rate for that vehicle type.

| Type | 2026 | 2036 | 2051 | Growth to 2051 |
|---|---|---|---|---|
| Cars | 16,365,000 | 18,516,000 | 21,561,000 | 32% |
| Light commercials | 4,300,000 | 5,326,000 | 6,768,000 | 57% |
| Rigid trucks | 704,000 | 824,000 | 1,042,000 | 48% |
| Articulated trucks | 131,000 | 154,000 | 195,000 | 49% |
| Buses | 106,000 | 122,000 | 146,000 | 38% |

- Recon's own 2026 count of trucks is 79% of the census, so Recon supplies growth only.
- Some 17,365 census vehicles sit in postcodes that could not be matched, and are left out.
- Road diesel in the balance below still comes from Recon and needs restating with census counts.
- **Site fleets are not projected yet.** Recon's output by state and industry is loaded for this. It has coal output at 2.2 times its 2026 level by 2051, partly because it falls 18% from 2025 to 2026. Coal therefore follows closure dates and government coal outlooks instead (section 5).

### The site is the unit of analysis

Results are calculated and reported for each site. Areas such as SA2s have two jobs only: they hold official totals that the sites must add up to, and they link to SERVO and Recon.

| Step | What happens |
|---|---|
| 1. List premises | Load every business location with its coordinates, category and brand. Overture Maps holds 1.56 million Australian places, many of them closed or repeated, against 2.8 million trading businesses. OpenStreetMap fills gaps and adds building outlines |
| 2. Remove duplicates | Match against named sites, then between sources, by distance and name |
| 3. Classify | Turn each category into an industry and an activity type, such as supermarket, concrete plant or cafe |
| 4. Size | Use floor area from building outlines, then scale so jobs match official totals for that industry and area |
| 5. Assign activity | Deliveries, vehicles and machines from rates for that activity type and size |
| 6. Balance | Scale each area and industry so fuel, vehicles and business counts match official statistics |

Every site carries an evidence level: stated, measured, or modelled. A modelled cafe is a reasonable typical cafe at a real address, not a record of that cafe's actual deliveries.

**Privacy rule.** Businesses at commercial premises are shown at their location. Businesses run from homes are kept as totals for a postcode or area. The model does not publish a record about a private person.

### Fixing the small business problem

Jobs are recorded at offices, but plant and vehicles work elsewhere. Three groups need different treatment:

| Group | Where activity is placed | Data |
|---|---|---|
| Builders and civil contractors | At building sites, weighted by project value | Development applications with coordinates in NSW; councils and ABS building approvals elsewhere |
| Trades and mobile services | Base: where vehicles are garaged. Trips: to homes and building sites nearby | Vehicle census by postcode (held in the SERVO folder), light commercials only |
| Farms | On farmland, by crop and herd | Land use maps; mesh blocks marked primary production as a start |

Businesses with premises, such as cafes and workshops, are placed from the premises list. Business counts by area, industry and size then set the totals for all four groups. Roughly 1.8 million of the 2.8 million businesses have no employees, so most of what the premises list misses should be sole traders without a shopfront.

### National diesel balance

| Component | ML | Basis |
|---|---|---|
| Road vehicles | 16,690 | Recon, 2025 |
| Off-road diesel at named sites | 8,918 | This model, 2024-25 |
| Rail operators | 1,106 | This model, 2024-25 |
| Off-road diesel elsewhere | 5,040 | National statistics less named sites, 2023-24 |
| **Total** | **31,754** | **97% of the 32,898 ML in national statistics for 2023-24** |

The first three rows are independent of the national total. The fourth is a remainder, so it closes by design within each state and sector. The other 3% may include marine use and timing differences.

### Layer 1 results: mining diesel by state, ML

| State | This model, 2024-25 | National statistics, 2023-24 |
|---|---|---|
| NSW | 1,544 | 1,495 |
| Queensland | 2,937 | 2,688 |
| Western Australia | 3,613 | 3,213 |
| South Australia | 148 | 154 |
| Northern Territory | 93 | 92 |
| Victoria | 72 | 66 |
| Tasmania | 52 | 55 |

The model is 9% above the statistics in total. Different years explain some of this. Overstated small sites may explain the rest.

Of the 4,204 NPI-only sites, 870 have a diesel estimate. The other 3,334 report no diesel-like NOx, which usually means they are below the inventory's fuel reporting threshold. They are listed but left to layer 3, not given a made-up number.

### Layer 2: named networks

**Woolworths.** The company told an ACT inquiry in 2022 that it averaged over 28,000 truck movements a week from distribution centres to about 1,300 sites, plus 7,000 inbound. That is about 22 deliveries per site per week. Its fleet was 2,400 haulage trucks and light commercials, including over 1,000 home delivery vehicles.

**Coles.** No published truck or trip count was found, so Coles is given Woolworths' deliveries per store. Coles reports 0.73 Mt CO2-e for all upstream transport in 2025-26.

**How each store gets its trips**
1. Stores come from OpenStreetMap: 1,131 Woolworths, 865 Coles and 177 BIG W, after merging double entries. Published counts are 1,137 and 861 to 874 for the first two.
2. 32 distribution centres are listed in 01_evidence/distribution_centres.csv with role, area served, source and how precisely each is located. Five are placed only to suburb level.
3. Each store is linked to the quickest eligible centre for ambient goods and for fresh goods, by driving time on roads of tertiary class and above, both ways.
4. The published 28,000 trips a week are shared across Woolworths and BIG W stores. Small formats count half.
5. Trips, distance, truck hours and fuel follow for every store and centre.

**Checks not used to build it**

| Centre | Stores in the model | Published |
|---|---|---|
| Coles Redbank | 217 | 219 |
| Coles Kemps Creek | 233 | 229 at full capacity |
| Woolworths Moorebank regional | 266 | Over 266 once fully operational |

Redbank's southern limit (Laurieton) was an input, which helps the first two.

**Results, 2026 network, round trips up to 1,500 km**

| | Woolworths and BIG W | Coles |
|---|---|---|
| Trips a week | 27,200 | 18,200 |
| Truck kilometres a year, million | 325 | 191 |
| Trucks kept busy | 1,360 | 840 |
| Diesel, ML a year | 93 to 173 | 55 to 102 |

- Woolworths' own 2022 fleet of 2,400 less over 1,000 home delivery vehicles leaves up to about 1,400, close to the model. The published figure also includes supplier haulage, so this is a consistency check only.
- The high end uses the ABS average for articulated trucks (53.1 L per 100 km) and an empty return. The low end uses the rigid truck average (28.6).
- Another 80 stores have round trips over 1,500 km, mostly in the NT, north Queensland and north WA. Rail, sea and road trains are likely there, so their trips are kept apart and left out of the table.
- Left out: supplier inbound, national centre linehaul, liquor, home delivery, and three Tasmanian BIG W stores supplied by sea.

The same recipe suits Aldi, Metcash, Bunnings, Australia Post, fuel tankers, concrete, waste and buses. Fleet evidence so far covers Australia Post (over 12,500 vehicles, 6,832 electric), Cleanaway (over 6,350) and Patrick Terminals (130 straddle carriers).

### Layer 3: every other business

| Step | Method | Data |
|---|---|---|
| 1. Count businesses | Businesses by SA2, industry and size, including sole traders | ABS Counts of Australian Businesses |
| 2. Give them vehicles | Vehicles per business by industry and size | Fitted so totals match the vehicle census by postcode |
| 3. Give them kilometres | Kilometres by vehicle type and industry | Recon by SA2; last ABS vehicle use survey (2020) |
| 4. Give them trips | Trip rates by activity, such as a plumber, cafe supplier or courier | Travel and freight surveys |
| 5. Give them machines | Off-road machines by industry | Environment council inventory, updated to current fuel use |
| 6. Close | Fuel matches national statistics by state and industry | Energy statistics and ABS Energy Account |

Home-based businesses stay statistical, such as "a sole-trader builder in Blacktown". Businesses with premises are placed at them.

**Built now: where every business is.** ABS counts 2.81 million businesses at June 2026.

| Group | Number | How it is held |
|---|---|---|
| Home-based or no premises | 2,019,767 | Totals by SA2, industry and size only |
| With premises | 793,244 | See the next two rows |
| Places found on the map | 682,828 | Name, coordinates, industry tag. Another 16,505 are mapped with no clear industry or area |
| Placed statistically | 251,567 | By mesh block of the right type. 43,888 sit in areas with no suitable mesh block and stay at SA2 |

The last two rows add to more than 793,244 because ABS counts a chain once but the map holds each branch. Non-farm businesses with no employees count as home-based, as do those with one to four employees in construction, transport, professional and administrative services.

OpenStreetMap alone covers shops and food well but held only 3,488 manufacturers, against 47,205 with premises. Overture Maps raises that to 27,821, or 59%.

**Adding Overture Maps.** The December 2026 file lists 1,557,999 Australian places. Each goes through these steps:
1. Drop closed, unnamed and doubtful places (score under 0.5).
2. Turn its category into an industry, using config/overture.yaml. Where the category is vague, a word in the business name decides, such as "joinery" or "haulage". Where the category is clear, the name rule agrees with it 83% of the time.
3. Merge near-duplicates, then match to OpenStreetMap by name and distance. 153,292 OpenStreetMap places were also in Overture.
4. Trades, consultants, home salons and similar with no shop or factory within 100 m are probably at someone's home. 76,021 are counted by area and not listed.
5. Hold each industry to the ABS count. Overture lists far more places than exist: about 259,000 retail places against 76,708 retail businesses with premises. OpenStreetMap confirms 41% of the top-scored shops but 11% or fewer of most scored below 0.9, so the score separates live from stale listings. Places are kept in order of score until each SA3 reaches its ABS count. Well-supported ones (0.9 or more) can then fill any room left in the state. Branches of a brand are extra, because ABS counts a chain once.
6. Government, schools, clubs, mines and utilities are only partly counted by ABS, so only well-supported places are added.

This added 429,131 premises and left out 526,914.

| Industry | ABS, with premises | Mapped before | Mapped now |
|---|---|---|---|
| Manufacturing | 47,205 | 3,488 | 27,821 |
| Wholesale | 38,456 | 1,440 | 19,020 |
| Construction | 37,817 | 6,083 | 34,172 |
| Transport and warehousing | 8,922 | 14,241 | 18,333 |
| Retail | 76,708 | 74,894 | 127,101 |
| Accommodation and food | 77,560 | 61,052 | 94,882 |

**Limits.** 15,377 of the 27,821 manufacturers rest on weaker listings, so some will have closed or moved. "Manufacturing" includes 2,574 wineries and about 4,200 printers. ABS places a business at its main address, which may not be where it operates.

Phone numbers, emails and web links are never read.

**Road fuel by industry** now uses ABS Energy Account Table 4. Diesel used by the owning industry less its off-road use leaves 41 PJ for farming, 34 PJ for manufacturing, 101 PJ for construction and 94 PJ for commercial businesses. It is still spread by jobs. The next step moves it to where vehicles are garaged.

### Vehicles at every business premises

Every business premises now has a typical fleet: eight vehicle types at 699,333 mapped premises, with the rest held by small area or as home-based totals. Run `python -m onsite business`.

1. ABS counts businesses in 497 industry classes, by state and size. These are grouped into 35 kinds, such as road freight, trades or waste.
2. Each kind has vehicle rates in config/business_fleet.yaml. Bigger businesses have fewer vehicles per worker.
3. Each vehicle type is scaled to a national control. Trucks and buses use the 2026 vehicle census by state.
4. Vehicles are shared among premises by kind of business and building size. No site gets more than a large business of its kind would run, such as 250 workers for road freight.
5. General government is missing from ABS business counts, so its vehicles follow public sector jobs.

| Type | Total | Likely range | Control |
|---|---|---|---|
| Utes and vans | 2,539,000 | 2.15 to 2.84 million | Census x 59% business travel (BITRE) |
| Rigid trucks | 705,000 | Counted | Census |
| Articulated trucks | 127,000 | Counted | Census, less those at named sites and store networks |
| Buses | 90,000 | 79,000 to 101,000 | Census x 85%, judgement |
| Cars | 1,100,000 | 0.8 to 1.4 million | Fleet industry surveys |
| Forklifts | 140,000 | 98,000 to 186,000 | About 14,300 sales a year x 10 years |
| Tractors and harvesters | 272,000 | 200,000 to 320,000 | 2005 inventory. Sales of 9,521 tractors in 2025 suggest slow turnover |
| Construction machines | 61,000 | 45,000 to 110,000 | 2005 inventory cut to fit fuel use |

**Tests**

| Check | Model | Comparison | Used in the build? |
|---|---|---|---|
| Rigid trucks: SA3 districts within a factor of two of registrations | 90% | Population alone: 66% | No |
| Utes and vans, same test | 89% | Population alone: 74% | No |
| Buses, same test | 77% | Population alone: 73% | No |
| Articulated trucks, same test | 53% | Population alone: 40% | No |
| Vehicles in fleets of more than 200 | 13% | 40% (fleet association) | No |
| Road fuel: retail, wholesale and services | 152 PJ | 164 PJ (ABS) | Partly |
| Road fuel: construction | 100 PJ | 125 PJ | Partly |
| Road fuel: manufacturing | 27 PJ | 39 PJ | Partly |
| Road fuel: farming | 24 PJ | 52 PJ | Partly |
| Road fuel: transport | 221 PJ | 318 PJ, including ships and ferries | Different basis |
| Farm trucks | 62,600 | 71,300 registered in 2013 | Yes |
| Trucks run by transport firms | 42% | 40% in 2000, 42% in 2006 | Yes |
| Articulated trucks run by transport firms | 73% | 74% in 2006 | Yes |
| Buses run by bus companies | 41,000 | 43,700 in 2020 | Yes |

Yearly distance was cut for utes and vans (15,300 to 13,200 km) and buses (25,700 to 22,000 km), so that road fuel by vehicle type matches the national transport yearbook. The industry fuel checks above fall as a result.

**Limits**
- A premises gets the typical fleet for its kind, not its own. A glazier shown with 14 utes may have two or thirty.
- The rates are judgement, adjusted by hand until totals matched the evidence.
- Articulated trucks are placed poorly. Many are probably registered away from where they work.
- Very large fleets are too small. Published fleet counts for the biggest operators would fix this.
- Light vehicles at mines may overlap with underground support vehicles at named mines.
- Building sites hold no vehicles of their own yet. Construction vehicles sit at the firm's base.

All evidence is in 01_evidence/business_fleet_evidence.csv.

### Transport moves and archetypes

Every vehicle is placed in one of 20 transport moves, and the moves in eight archetypes that share a way of switching. Run `python -m onsite archetypes`. Settings are in config/archetypes.yaml.

| Archetype | Where it takes on energy | Vehicles | Fuel, ML a year | Share of fuel |
|---|---|---|---|---|
| 1. Heavy haul on one site | On site, during the shift | 6,439 | 4,451 | 16% |
| 2. Machines that work in place | On site, during the shift | 342,914 | 6,762 | 24% |
| 3. Yard and crew vehicles | At base | 150,636 | 382 | 1% |
| 4. Trains | Along the way | 1,770 | 1,106 | 4% |
| 5. Long-haul road | Along the way | 95,082 | 3,878 | 14% |
| 6. Return-to-base rounds | At base | 328,562 | 2,491 | 9% |
| 7. Heavy, for a firm's own use | At base | 452,836 | 2,391 | 9% |
| 8. Light fleets | At base | 3,688,379 | 6,342 | 23% |

- Machines at mines are 0.4% of business vehicles and burn about 30% of the fuel.
- The chart places each move by distance on a working day and loaded weight. Weights, working days and off-road distances are judgement. They do not change any count.
- Haul trucks are given 53% of surface mine diesel, up from 44%. The NSW Environment Protection Authority's survey of 58 coal mines found 62% in 2012, which may include water carts. Duralie mine reported 43% in 2024. Truck burn rates imply over half.
- Fuel is diesel, petrol and gas counted as litres. Private cars, ships and aircraft are left out.
- "Articulated freight" averages about 260 km a day, but mixes local shuttles with interstate trucks. Section 5 splits road trucks by distance from base.

### Known weaknesses in layer 3
- **Mining diesel differs between official sources.** ABS gives 449 PJ used by the mining industry in 2023-24, while the energy statistics give about 300 PJ used in mining activity. Rail, on-site power and contractors could explain part of the 149 PJ gap (about 3,900 ML), but not clearly all of it. This model sits near the lower figure. Fuel tax credits claimed by mining in 2024-25 point to about 9,100 ML and Grattan has 8,052 ML, so the ABS figure (11,632 ML) now looks like the outlier.
- Off-road diesel follows jobs, and construction jobs are often recorded at head offices. Central Sydney is therefore overstated and building sites understated. The site-level design above fixes this once the data is loaded.
- Utilities diesel (1,054 ML) is mostly remote power stations and should be placed at them.
- The machine inventory uses 2005 counts. Its construction machines imply about 2,100 ML, against 686 ML in the statistics. Part of the gap is mining machines listed under construction. The fuel check above leaves roughly 40 PJ (1,000 ML) or less of construction fuel for machines, which supports the lower figure. The count is cut to 61,000 to suit.
- The state fuel table came from a secondary source with garbled headings, matched by checking sums.

### Next sites and sources

| Wave | Content | Main sources |
|---|---|---|
| Done | Locate named sites: 4,407 of 4,432 placed in an SA2. Most of the rest are offshore or national fleets | ABS boundaries |
| Done | Store deliveries for three chains; premises from OpenStreetMap and ABS | OpenStreetMap, ABS |
| Done | Vehicles at every business premises | ABS business counts, vehicle census, industry surveys |
| Next | Fuel by premises; published counts for the largest fleets; remote generators | Company reports, NPI point emissions |
| Then | More networks: Aldi, Metcash, Bunnings, parcels, fuel | Company sources, OpenStreetMap |
| Then | Ports, airports, quarries, concrete, waste, buses, farms | Operator reports, state registers |

## 5. How assets decarbonise

### Options

| Option | Suits | Main constraint |
|---|---|---|
| Efficiency and payload management | All fleets, now | Small saving; does not reach zero |
| Renewable diesel or biodiesel blends | Existing fleets | Price and supply |
| Diesel-electric trolley assist | Long, stable ramps and electric-drive trucks | Pit life and layout, power supply |
| Battery with static fast charging | Light vehicles and small plant now; large trucks later | Truck availability, charging downtime, peak power |
| Battery with trolley or dynamic charging | Deep, high-volume pits | Infrastructure cost and pit stability |
| Battery swap | High-use trucks, yards | Spare packs, standardisation |
| Cable-fed shovels, excavators, drills | Large, slow-moving plant | Power reticulation in the pit |
| Conveyors and in-pit crushing | New pits or major expansions | Capital, loss of flexibility |
| Hybrid and battery retrofits | Diesel-electric trucks and locomotives at engine rebuild | Manufacturer support |
| Battery or battery-diesel locomotives, overhead line | Private rail | Range, charging points, corridor capital |
| Hydrogen fuel cell or combustion | Very remote sites, high energy need | Delivered hydrogen cost, efficiency, supply |
| Solar, battery and grid supply | Generators and pumps | Connection distance, mine life |

Large battery trucks are not yet a normal purchase option. BHP and Rio Tinto began a two-truck trial at Jimblebar in 2026, and Rio Tinto does not expect battery haul trucks in the Pilbara before 2030. Fortescue plans several hundred by 2030. The base case needs an availability year for each class, with early and late cases.

### Decision method

Decisions are made for each **asset group**: one site, one equipment class, one age band.

**Step 1. Is there a decision this year?** Triggers are end of life, engine rebuild, fleet expansion, mining contract renewal, or a policy obligation. At large mines, trucks are retired early only as part of a whole-site conversion.

**Step 2. Which options are possible?** Each must pass every gate:
- commercially available in that class and year
- enough mine or site life left to use the asset and infrastructure
- physically suited to the site (ramp, depth, duty, climate)
- power or fuel available by then, using KILN headroom and connection lead time
- within manufacturer supply limits for Australia

**Step 3. What does each cost?** For large mines, see the next heading. For the rest, annualised cost per unit of work:

    capital + maintenance + energy + infrastructure share + lost productivity
      + carbon cost - grants - tax effects

Infrastructure is shared across the site and lumpy, so step 3 compares whole-site packages (for example "trolley plus battery trucks") as well as single assets.

**Step 4. Who decides, and how?** The buyer may not be the mine owner.

| Decision-maker | Hurdle and behaviour |
|---|---|
| Major miner, own fleet | Lower hurdle, public targets, trials before scale |
| Mid-tier or single-mine owner | Higher hurdle, limited capital, short mine life |
| Mining contractor | Payback within contract, resale value matters, mine owner often buys the fuel |
| Government or regulated operator | Procurement rules and policy mandates |
| Small business | Upfront cost dominates, buys second-hand |

**Step 5. How much switches?** Option shares follow a logit on cost, so near-equal options split and clear winners dominate. A learning limit then caps the pace, such as trial, first fleet, full roll-out. Company commitments enter as a separate scenario. The one exception so far is Fortescue's announced trucks (OD-50), and results are shown with and without them.

**Step 6. Update the site.** Roll stock, fuel, electricity and emissions forward a year, then repeat.

### Large mines: one decision for the whole site

A mine cannot switch one truck at a time (Tom, 23 Dec 2026). Power supply, chargers, haul roads, crews and workshops change together. So each large open-cut mine makes one choice for the site (src/onsite/decision/site.py, OT-045 and OT-047).

1. **Carry on.** Each truck is renewed after 14 years with diesel or a hybrid, whichever is cheaper. Hybrids need no site conversion.
2. **Convert in a given year.** The whole fleet changes over two years.
3. **Gain** = what carrying on would cost, less what converting costs, over the years the mine has left and at the return the owner needs:

       fuel, power and upkeep saved on haul trucks
       + saving on support machines, which can plug in only once the site has converted
       - price of battery trucks - value lost in trucks replaced early
       - chargers - shared site works - output lost by the whole mine

4. The mine converts in the year that gains most, no sooner than its place in the supply queue. Years up to 2060 are compared, so a mine that gains by waiting is not pushed to convert by 2050.
5. Owners differ. Each gets a random leaning, so some convert at a small loss and some hold out for more.
6. When a mine other than coal closes, a new mine takes over the work and chooses afresh. It loses no output and scraps nothing.

Shared site works are $40 million plus $0.7 million for each ML of site diesel. With chargers that is about $1.6 to 1.9 million per ML at a large mine, against about $1.9 million in Fortescue's budget. Trucks due up to four years before a conversion are kept going until then.

**Who else converts as a whole.** Smaller open cuts carry the same costs, spread over their trucks, and their support machines follow haulage. Underground mines are decided machine by machine, because the Macassa mine in Canada built up its battery fleet from 2011 with diesel still running. So are trains, depots and road fleets.

This replaces the four pilots, which compared one truck with another.

### The options each buyer has

| Option | How it is costed | Assumption |
|---|---|---|
| Fixed charging | Dearer truck, chargers, extra trucks for charging time | OT-021 to OT-028, OT-037 |
| Battery swap | 50% more on the battery's added price and on charging equipment, for spare batteries and stations. Fewer extra trucks, cheaper power | OT-043 |
| Plug-in hybrid | 10 to 35% dearer and cuts 12 to 50% of fuel, by vehicle. Haul trucks can also be refitted half way through life | OT-044 |
| Hydrogen | $12 a kilogram | OT-039 |
| Renewable diesel | $3.50 a litre in 2026, rising to $5.04 in 2040 and $5.02 in 2050 as fuel from fats and oils runs out. Same excise and credit as diesel. See The price of renewable diesel | OT-040, OT-056 to OT-058 |

Fixed charging and swap are compared with each other first, then stand as one choice, so two near copies do not win twice the buyers. Buyers held back by supply take their next best option.

### Opportunity cost: output lost while a site converts

Lost output is charged at full revenue, as Tom asked (OT-045). At a mine it falls on the whole site, not on the trucks being changed.

    lost output = days of the whole mine's output lost x value of a day's output

- **Days.** 20 for fixed charging, 18 for swap and 25 for hydrogen, with a range of 5 to 60. They are net of stockpiles, spare trucks and extra shifts. **No public figure was found, so this is a judgement.** For scale, Rio Tinto planned a two-week shutdown at Hope Downs 4 in 2017.
- **Value of a day.** National export earnings by mineral, spread over the model's haul trucks: $270,000 a truck a day for iron ore, $200,000 for gold and $75,000 for coal.
- **Result.** 20 days costs a typical iron ore mine $205 million and a typical coal mine $62 million.
- **Other vehicles** lose the output of the vehicle being changed: 6 days for an underground truck, 10 for a locomotive, 2 to 4 for a road truck.

Because the days are so uncertain, the model also gives the most days each mine could lose and still gain (02_processed/mines_cases.csv). Ore not dug this year could be sold later, which would lower the true cost. That is not counted.

### When sites shut

Settings are in config/closures.yaml, and results by site in 02_processed/site_closures.csv.

1. 59 of 95 coal mines with diesel, and 53 other mines, have an end date. They come from approvals, owners' mine lives and reserves (01_evidence/mine_life_evidence.csv). The search of December 2026 added or changed 60. Each date has a range. A date from reserves is a floor, because mines often find more, so the high end is set 6 to 12 years later. That is a judgement. Queensland coal mines with no date are taken to end by 2050, because they were left off the government's list of the 12 mines whose plans ran past 2050 (January 2022).
2. Total coal output follows a path half way between the government's emissions projections and Treasury's net zero modelling, which differ widely (total coal down 15 to 26% against 42 to 51% by 2035). Thermal and metallurgical coal have separate paths.
3. Where dates and demand do not match, mines are closed or extended at random, 300 times. A mine's result is the chance that it is still open, not a forecast.
4. Coal work that ends is not replaced. Other mines draw a life from reserves, and their work moves to new mines in the national total.
5. Coal power stations shut on their owners' dates.

Weighted by fuel, 61% of today's coal mining is still running in 2040 and 50% in 2050. For thermal coal it is 43% and 31%. The kind of coal at each mine is from general knowledge.

### All large open-cut mines

`python -m onsite mines` runs the decision at all 92 large open-cut mines and 3,954 haul trucks, with every option. Every input is drawn at random 2,000 times.

| Case | Battery share 2035 | 2040 (likely range) | 2050 (likely range) | Hybrid share 2040 |
|---|---|---|---|---|
| Current settings | 9% | 10% (6 to 22%) | 37% (1 to 61%) | 22% |
| Fuel tax credit cap | 13% | 49% (11 to 49%) | 83% (18 to 89%) | 14% |
| $88 carbon price | 9% | 11% (7 to 24%) | 45% (2 to 64%) | 21% |
| Cap and four-year ramp-up | 25% | 54% (14 to 59%) | 84% (21 to 91%) | 12% |
| Five days lost | 9% | 13% (7 to 29%) | 60% (2 to 84%) | 18% |
| Cap and five days lost | 20% | 68% (16 to 69%) | 97% (47 to 99%) | 9% |
| Cap and sixty days lost | 10% | 35% (7 to 31%) | 59% (2 to 64%) | 20% |
| No hybrids or battery swap | 9% | 10% (7 to 23%) | 45% (1 to 58%) | 0% |
| Without Fortescue's plan | 0% | 1% (0 to 13%) | 34% (0 to 59%) | 24% |

Shares are for mines still open. Battery counts fixed charging and swap. Many mines sit near break-even, so the central line is far from the average of all random runs, which is 21% in 2050 on current settings and 58% with the cap. Read the central line with care.

- **On current settings 4 large mines could bear 20 days of lost output.** 20 could bear any at all. Apart from Fortescue's plan, conversions wait until the 2040s.
- **With the cap, 23 mines could.** The best iron ore mine could bear 24 days and a typical one 7.
- **The yearly fall in the battery truck price decides the 2050 result.** The model takes 1.5% a year, a judgement. CSIRO's battery path explains only 0.5 to 0.8%. At 0.7% the battery share in 2050 is 4% on current settings, not 37%. Results went from 54% to 37% in version 1.9 because support machines now pay for new batteries.
- **Fortescue's plan loses money on these inputs.** Either its costs are lower or it counts things left out here.
- **Hybrids still work against conversion, but less.** Without hybrids or swap, 45% of haulage would be on batteries in 2050, not 37%.
- **The end date is still the fact to find first.** Alone it causes 60% of the uncertainty at one mine. 72 of 92 large mines have a date from an approval, the owner or reserves. The Super Pit moved from 2034 to 2050 in version 1.8, on the company's own statement and a 25-year power contract.
- **The cap falls on few companies.** 28 groups claim more than $35 million a year on this model's figures, and burn 82% of mine diesel.

**Outside check.** A peer-reviewed study by Imperial College and Komatsu (Journal of Cleaner Production, 2026) puts a battery fleet between 1% cheaper and 7% dearer than diesel on made-up mines, before lost output. No official figure for battery haulage in 2050 was found.

### Paths to 2050 for every vehicle group and site

`python -m onsite paths` gives every vehicle group and named site a yearly path. Inputs are OT-037 to OT-052 and OT-056 to OT-058, and settings are in config/transition.yaml.

1. Each year, vehicles that reach the end of their life, plus growth, are bought new.
2. Buyers compare the yearly cost of every option. Near-equal costs split the choice.
3. Each option can only take work it suits, and supply ramps up along an S-curve.
4. Road trucks are split by distance from base (within or beyond 100 km) and into thirds by how hard they work. A truck starts in the hardest-working third and is sold on to the middle and then the lightest. New trucks therefore replace far more fuel than old ones. Austroads (AP-R637-21) has the oldest half of trucks doing 11.5% of the kilometres; these settings give 13%.
5. Beyond 100 km, SERVO's electric share is used as it stands. SERVO was rerun on a copy on 24 December 2026 with this model's truck prices and with new trucks doing most of the kilometres (OD-77). Tom's own SERVO files were not changed.
6. Rules in force set a least share of electric purchases: the New Vehicle Efficiency Standard for cars, utes and vans, and state rules for buses (OT-048).
7. Each site takes the path of its groups, times the chance that it is still open.

| Policy | Emissions 2040, Mt | 2050, Mt | Cut 2026 to 2050, Mt | Cost |
|---|---|---|---|---|
| Current settings (75.8 Mt in 2026) | 57.1 | 44.7 (42 to 53) | | |
| Fuel tax credit cap | 54.1 | 41.3 | 42 | Saves government $30 billion |
| $88 carbon price | 56.9 | 44.3 | 5 | Small |
| Electric truck vouchers | 56.8 | 44.5 | 4 | $3.7 billion, $846 a tonne |
| 10% renewable diesel mandate | 48.2 | 34.9 | 162 | $100 billion to fuel users, $617 a tonne |
| SERVO's highway program | 56.3 | 41.0 | 27 | $1.3 billion, $48 a tonne |
| All five | 45.0 | 29.2 | 223 |  |
| Net zero package | 22.5 | 0.1 | 621 | See below |

Costs are not discounted, and lost fuel excise is not counted. SERVO supplies the cost of its program and of grants for long-trip trucks.

**One change at a time**

| Change | 2050, Mt | 2026 to 2050, Mt |
|---|---|---|
| Diesel falls back to 2025 prices, $1.55 a litre | +6.1 | +68 |
| No battery swap or hybrids | +2.0 | +67 |
| No coal mine or coal power station shuts | +2.6 | +56 |
| Three times the days lost, so 60 at a mine | +2.3 | +23 |
| Coal follows the official emissions projections | +1.4 | +33 |
| Lost profit counted instead of lost revenue | -1.0 | -11 |
| A quarter of the days lost, so 5 at a mine | -1.2 | -13 |
| No output lost while switching | -1.9 | -20 |
| Coal follows Treasury's net zero modelling | -1.3 | -32 |
| Highway chargers wherever trucks need them | -8.9 | -84 |
| Diesel at $2.50 a litre, not $1.85 | -11.8 | -139 |

**What it shows**
- **Growth eats up almost half of what battery vehicles cut.** Freight and travel growth adds 19 Mt by 2050. Closures take back 5, battery vehicles cut 38 and hybrids 6.
- **Long trips are the largest thing left.** In SERVO's rerun, 5% of articulated and 29% of rigid truck kilometres beyond 100 km are electric in 2050 without new policy. Articulated trucks barely move, because few highway chargers get built.
- **SERVO's highway program now does more.** It cuts 27 Mt by 2050 (was 12) at $48 a tonne (was $86).
- **Hard-working trucks near base already cost less on batteries on these prices.** Supply and buyer caution hold them back.
- **The diesel price matters most.** A fall back to 2025 prices adds 6.1 Mt in 2050.
- **Trolley lines** pay if they cost under $1.8 million a haul truck at a typical large mine, or $3.2 million with the cap. One trade source puts a line near US$6.5 million a kilometre, so trolley is still not in the paths.

**Outside checks**

| Item | Model | Published | Note |
|---|---|---|---|
| Electric share of truck work in 2035 | 11.7% | 1% (Australia's emissions projections 2025, DCCEEW) | Official figure rests on BloombergNEF. The 2026 edition is out but its site refused the reader, so this is still the 2025 edition |
| Electric share of truck work in 2040 | 29.9% | 4% (Australia's emissions projections 2025, DCCEEW) | As above. The two sides of this gap need an explanation from DCCEEW |
| Trucks with no tailpipe emissions in 2050 | 49.1% | 62% (Australian heavy vehicle study, no new policy) | University preprint, not yet peer reviewed. It has diesel rising to about $4.80 a litre |
| Truck emissions in 2050 | 14.0 Mt | 5.2 Mt (Deloitte for the trucking association, base case) | Its base case includes measures that are not law. Its 2026 figure is 22.6 Mt and the model has 22.4 |
| Electric share of company cars in 2030 | 26.5% | 12.5% (CSIRO for AEMO, all cars) | Company cars are replaced about every six years, all cars about every 22 |
| Electric share of company cars in 2050 | 82.6% | 81.1% (CSIRO for AEMO, all cars) | AEMO includes plug-in hybrids |
| Hydrogen share of trucks and buses in 2050 | 0.1% | 3% (CSIRO for AEMO, long run) | CSIRO range 1 to 5% |
| Truck and bus emissions in 2040 | 18.3 Mt | 26 Mt (Australia's report to the UN, December 2026) | The official road model sets no electric truck uptake, so it is a view of travel, not of technology. It has 24 Mt in 2026 |
| Fall in mining fuel emissions, 2026 to 2040 | 30.5% | 61% (Australia's report to the UN, December 2026) | Official figure is stationary energy in mining, 23 Mt in 2025 to 9 Mt in 2040, and includes gas. It counts the Safeguard Mechanism and the coal outlook |

**Limits.** Prices, suited work, lost days and ramp-up years are low confidence and many are judgement. Farm, mine support and light vehicles still use one average vehicle per group. Rail that hauls coal does not shrink with coal yet.

### Why emissions stay high, and what the December 2026 corrections did

Emissions in 2050 on current settings, by the first reason that applies (02_processed/paths_why.csv):

| Reason | Mt |
|---|---|
| Buyers still choose diesel or a hybrid | 14.0 |
| Long trips with no charger on the road | 11.5 |
| No battery machine can do the work yet | 9.2 |
| The mine has not converted | 5.2 |
| Older vehicles still in use | 3.6 |
| Generators and pumps | 1.2 |

Part of the earlier slow fall was the model. 2050 emissions after each correction, in order. Mine end dates and the haul truck share of diesel are at their new values in every row.

| Correction | 2050, Mt |
|---|---|
| Before | 58.9 |
| Old trucks drive far less than new ones | 52.7 |
| Truck prices from CSIRO, AEMO and university work | 51.1 |
| Haul truck price from Fortescue and Liebherr's contract | 49.2 |
| The efficiency standard for cars and utes counted | 49.2 |
| Buyers agree more as the market matures | 44.8 |
| Electric truck sales start where they are now, under 1% | 45.0 |
| Farm, building and mine machines cost more and fewer suit batteries | 45.4 |
| SERVO rerun with new truck prices and truck ages | 44.7 |

Buyers agreeing more is the least certain. It assumes buyers differ half as much by 2045 as now, set so that truck sales near base reach CSIRO's long run range of 80 to 98%.

### The net zero package

Seven steps, each added to the one before (config/transition.yaml, net_zero). A sales standard cannot force a battery onto work it does not suit. That work is left for renewable diesel.

| Step | 2050, Mt | Cut 2026 to 2050, Mt | Cost to the economy, $ billion |
|---|---|---|---|
| Fuel tax credits end by 2035, except on farms | 39.0 | 67 | 0 |
| All new cars, utes, vans and buses electric by 2035 | 34.2 | 76 | -20 |
| Truck sales standard of 90% in 2040, with highway charging | 25.1 | 113 | -23 |
| Large mines convert by 2040 and new mines start electric | 23.9 | 21 | 2 |
| Sales standards for off-road machines and trains | 18.1 | 64 | 16 |
| Generators and pumps move to grid power, solar and batteries | 17.1 | 16 | -2 |
| Renewable diesel replaces all diesel that is left by 2050 | 0.1 | 264 | 259 |

- **Definition.** Tailpipe and site engine emissions. Methane and nitrous oxide from renewable diesel (0.1 Mt) and petrol in the last old cars (0.1 Mt) still need credits. Emissions from making fuel and electricity are not counted.
- **Cost to the economy** covers vehicles, chargers, site works, energy, upkeep and lost output, without taxes or credits. Capital is spread at 7%, the central rate of the Office of Impact Analysis. Costs are not discounted. Grid upgrades beyond the charger are left out.
- **The first six steps save $27 billion and leave 17.1 Mt.** Renewable diesel for the rest costs $259 billion, about $980 a tonne. It was $149 billion at a flat $3.50, the price when Tom accepted this for the last step on 24 December 2026.
- **Supply.** 5.6 billion litres a year in 2050 (5.4 to 5.9), or 37% of the 15 billion open to Australia: five from fats and oils with imports, and ten made here by AtJ and FT. Aircraft and others use 4.2 billion.
- **Later start for renewable diesel.** From 2040 instead of 2028 it costs $152 billion but emits 123 Mt more.
- **Credits instead.** Covering 17 Mt at $88 a tonne is $1.5 billion a year. The price could be much higher by then.
- **Five years late.** 5.4 Mt is left in 2050 and 226 Mt more is emitted by then.
- **Charging** takes 73 TWh in 2050, against 42 on current settings.

These are settings to test, not a recommendation.

### The price of renewable diesel

Fuel from fats and oils (HEFA) is the cheapest clean diesel, but there is little of it. Once it is used up, the next litre is made here from sugar and grain (alcohol to jet, AtJ) or straw and waste (Fischer-Tropsch, FT), which cost more. The price path is in src/onsite/policy/fuel.py.

1. **Supply.** Five billion litres a year of HEFA, imports included (Tom, 25 Dec 2026). The rest is made in Australia by AtJ and FT, from 2030. It grows from 3.9 billion litres of feedstock in 2030 (CEFC and Deloitte, Refined Ambitions, figure 32) to 10 billion in 2050, which is CSIRO's 12 billion less the 2 billion of HEFA Australia could make itself.
2. **Cost of each source.** The average of the report's two cases for 2025 (appendix figures B6-1 and B6-2). AtJ falls 0.65% a year and FT 0.23% (figure 33). Fuel from fats does not get cheaper, because the report expects demand to push fats up.
3. **From plant to site.** Fuel from fats is set at Tom's $3.50. What that adds to the cost of making it, $0.36 a litre, is added to every source. Excise alone is $0.54, so the whole price path may be a little low.
4. **Demand.** This model on the way to net zero in 2050, plus aircraft and others from the report's central case. A test fails if the model's own litres drift from the figure used.
5. **Price.** One market, so every buyer pays the cost of the dearest litre in use. Straight lines join the sources so the price does not jump.

| | 2026 | 2030 | 2035 | 2040 | 2045 | 2050 |
|---|---|---|---|---|---|---|
| Price at site, $ a litre | 3.50 | 3.65 | 3.90 | 5.04 | 4.97 | 5.02 |
| Low case | 2.99 | 3.09 | 3.26 | 4.44 | 4.66 | 4.46 |
| High case | 4.02 | 4.21 | 4.56 | 5.76 | 6.75 | 6.90 |
| Average over the next 15 years, at 7% | 3.85 | 4.20 | 4.69 | 5.04 | 5.05 | 5.02 |
| Fats and oils, billion litres | 0.1 | 1.7 | 4.6 | 5.0 | 5.0 | 5.0 |
| AtJ and FT, billion litres | 0 | 0 | 0 | 2.9 | 4.5 | 4.8 |

The five billion litres runs out in 2036. The low and high cases use the report's cheaper and dearer costs; the high case also has more demand from aircraft.

**Weak points.** The costs are for jet fuel, and the report says renewable diesel costs less. They leave out the maker's margin beyond a 10% return. FT is not proven at scale. Volumes were measured off a chart. The report itself expects fuel from hydrogen to enter in the 2040s, and it is left out here because it costs over $11 a litre today. If the country does not head for net zero, the HEFA lasts longer and the price rises later.

### What each company needs to do, by site

The dashboard tab By company turns the net zero package into a list for each site (src/onsite/outputs/companies.py, config/companies.yaml). It covers 116 companies that use 5 million litres of diesel or more a year at named sites.

- **Main step and year.** Large mines show the middle year of conversion over the random runs. Other sites show the kind of work that burns most, and the year from which the sales rule leaves almost no new diesel for work a battery can do.
- **Machines.** Counts by type, times the electric share of that kind of work at that site. They are averages over many runs, so they allow for closure.
- **Power** is yearly charging at a 40% load factor, which is a judgement. **Extra cost** is the added price of machines, chargers and site works the first time each is bought. It leaves out later replacements, power supply and fuel savings. Generators, pumps and machines with no count are not costed.
- **Responsibility** sits with the operator. Other owners and shares are shown beside it.
- **Public plans.** 177 statements from company reports, government pages and trade press, with links (01_evidence/company_plans.csv). Leaked documents and headline-only claims are left out.
- **Not covered.** Road fleets such as Linfox and Toll, because their depots are on no public list. Supermarket distribution centres are in, with trucks following the national path for store runs.

### What each site's cuts would cost

`python -m onsite macc` works out the abatement cost of every option at every named site, for a change made in each year from 2026 to 2050 (src/onsite/policy/macc.py, config/macc.yaml, OT-053 to OT-058). It is on the dashboard tab Cost of cutting, with the curve for a company beside the curve for one of its assets.

**Method**

    cost per tonne = present value of extra cost / present value of tonnes avoided

1. Costs and tonnes run over the shorter of the machine's life and the years the site has left.
2. Tonnes are what engines stop emitting, less what is emitted to make the power. Each site uses its own power supply where a source gives one (76 sites), and otherwise the grid of its state.
3. Cost to the economy uses 7% and leaves out fuel tax and credits. Cost to the owner uses the return that owner needs and diesel after tax credits. Neither has a carbon price, because the result is what a carbon price is compared with.
4. Options: hybrids, battery machines, converting a whole large mine (trucks, chargers, site works, trucks sold early, lost output and support machines), overhead lines, power for generators, and renewable diesel. Each electric option is tried on the site's own power and on new wind and solar.
5. An option is left out if making its power gives back more than half of what the engine saved. It mostly moves fuel from an engine to a power station, and its cost per tonne is divided by almost nothing.
6. Options for the same work replace each other, so they cannot be ranked and added up. If any option saves money, the first step is the one that saves the most dollars, not the most dollars a tonne (Taylor, Energy Policy, 2012). The curve then keeps the cheapest way to each deeper cut. Renewable diesel is charged at the average price over the years ahead, up to 15, and no step dearer than that is kept. So a dearer fuel lets more electric steps in.
7. A machine's price goes with its size. Machine numbers for costing are the site's litres over the litres a machine at that price burns, not the count at the site.

**What changes from year to year.** The price of battery machines, hybrid kits and battery trucks, the emissions of each grid, the price of renewable diesel, and the years each site has left. Diesel, power and chargers hold one price. Added prices of off-road battery machines fall 3% a year, close to CSIRO's battery path in the draft GenCost 2026-27. Battery pack prices rose 5% in 2026, so a steady fall is not certain.

**Results, million tonnes a year at or below each cost**

| Change made in, and cost to | $0 | $100 | $200 | $400 | Everything |
|---|---|---|---|---|---|
| 2030, the economy | 1.8 | 3.2 | 4.1 | 5.9 | 26.2 |
| 2030, the owner | 0.9 | 2.3 | 3.4 | 4.9 | 26.2 |
| 2035, the economy | 2.4 | 3.9 | 5.2 | 9.3 | 23.9 |
| 2035, the owner | 1.1 | 2.8 | 3.6 | 8.3 | 23.9 |
| 2040, the economy | 2.7 | 3.7 | 7.2 | 8.9 | 21.0 |
| 2040, the owner | 2.0 | 2.9 | 4.3 | 8.1 | 21.0 |

- **About 4.1 Mt a year in 2035 costs less than the official value of a tonne** ($157 in 2035, in 2023 dollars). It was 6.0 in version 1.8.
- **Renewable diesel is about $1,056 a tonne** for a site that starts in 2035, and carries 10.7 Mt. At a flat $3.50 it was $613 and 11.3 Mt. Whitehaven, the one owner to give a figure, put renewable diesel at over $1,000 a tonne.
- **Dearer fuel brings in more electric work, mostly for owners.** The steps up to $400 do not change, because renewable diesel was already dearer than that. Above it, electric and hybrid options in 2035 go from 12.5 to 13.2 Mt for the economy and from 9.9 to 13.0 Mt for owners. In 2040 they go from 11.2 to 12.6 and from 9.7 to 12.5. Most of the gain is large mines converting.
- **Charging on today's power supply gives back 36% of the cut** at the 68 large mines that could convert in 2035. New wind and solar costs more for each MWh but less for each tonne at most of them.
- **Large coal mines on the Queensland and NSW grids are the cheapest to convert.** The eleven cheapest cost $169 to $235 a tonne beyond the hybrid step in 2035. Iron ore mines cost $506 to $563, because a day of output is worth more and most run on gas.
- **Converting a mine gets cheaper.** Averaged over all large mines and held open, it falls from about $290 a tonne in 2035 to $170 in 2050.

**Why some steps cost less than nothing**

Burning 369 litres emits a tonne. At $1.85 a litre without excise those litres are worth $485. The power that replaces them costs $90 to $420. If the machine costs less than the difference, the step shows a saving. In 2035, 2.4 Mt sits below zero and saves $242 million a year.

Version 1.8 had 3.7 Mt below zero, down to -$3,917 a tonne. Most of the extreme values were error:

| Correction, added in order | Below zero, Mt | Saving, $ million a year | Lowest, $ a tonne | Up to $200, Mt |
|---|---|---|---|---|
| Before | 3.7 | 682 | -3,917 | 8.0 |
| Price follows the size of the machine | 4.4 | 658 | -2,161 | 6.8 |
| Trucks in small pits cost more | 4.1 | 596 | -2,161 | 6.5 |
| New batteries paid for, and options that hardly cut anything left out | 3.3 | 407 | -340 | 5.9 |
| Dearer battery trains, yard machines and spares | 3.0 | 363 | -299 | 5.1 |
| Hybrids pay for a second battery, and small ones come later | 2.5 | 259 | -299 | 5.4 |
| Backup generators stay on fuel | 2.4 | 242 | -299 | 5.2 |

What is left is real on these inputs, with three cautions:
- **It hangs on the diesel price.** At $1.55 a litre only 0.7 Mt is below zero.
- **Some of it happens anyway.** The model has about 0.3 Mt of it happening by 2035 with no new policy.
- **Owners may see costs the model does not:** staff time, training, scarce capital and the risk of a new machine. No plug-in hybrid haul truck is on sale.

**What renewable diesel would have to cost to justify electrifying**

A site that has to stop burning ordinary diesel can buy renewable diesel or electrify. The break-even price is

    diesel price + yearly extra cost of electrifying / litres it replaces

The diesel price cancels out. The new load runs on new wind and solar, so both choices cut emissions by about nine tenths or more. Prices are at site before the fuel tax credit, on the same basis as the price of renewable diesel above. Generators, and work batteries cannot do, are left out. Results for every site and year are in 02_processed/macc_parity.csv.

| Work, 2035 | Sites | Middle price, economy | Middle price, owner | If hybrids are also possible, economy |
|---|---|---|---|---|
| Underground trucks and loaders | 42 | $1.57 | $1.83 | $1.57 |
| Yard machines | 31 | $1.67 | $1.96 | $1.67 |
| Trains | 6 | $2.27 | $2.44 | $2.35 |
| Small open pits | 213 | $2.31 | $2.69 | $2.55 |
| Large coal mines | 34 | $2.36 | $2.59 | $2.52 |
| Large lithium mines | 3 | $2.66 | $2.90 | $2.98 |
| Large iron ore mines | 21 | $2.98 | $3.31 | $3.29 |
| Large gold mines | 6 | $3.26 | $3.55 | $3.64 |

- **Electrifying is the cheaper choice at 359 of 363 sites** in 2035, with 99% of the diesel batteries could replace, against a price that averages $4.69 over the years ahead. For the owner it is 356. Against hybrids on renewable diesel it is 356 for the economy and 352 for the owner. At a flat $3.50 the four figures were 349, 344, 343 and 253.
- **The exceptions mostly shut too soon,** such as Christmas Creek ($4.53), Yandicoogina ($4.55) and West Angelas ($4.01).
- **What moves it at large mines:** no lost output takes iron ore from $2.98 to $2.42 and coal from $2.36 to $2.20. Power a third dearer adds 17 to 22 cents.

**What moves it, 2035, cost to the economy**

| Input | $0 | $100 | $200 | $400 |
|---|---|---|---|---|
| Central settings | 2.4 | 3.9 | 5.2 | 9.3 |
| Diesel at $1.55 a litre, not $1.85 | 0.7 | 2.0 | 3.5 | 8.2 |
| Diesel at $2.15 a litre | 4.0 | 6.4 | 8.5 | 10.8 |
| Renewable diesel flat at $3.50, or at its low or high case | 2.4 | 3.9 | 5.2 | 9.3 |
| Discount rate of 3%, not 7% | 3.7 | 5.2 | 8.5 | 12.2 |
| Discount rate of 10% | 1.3 | 3.0 | 3.8 | 8.5 |
| Battery haul truck at the low price | 2.4 | 3.9 | 7.8 | 9.7 |
| Battery haul truck at the high price | 2.4 | 3.9 | 5.1 | 8.6 |
| No output lost in the change | 2.5 | 4.1 | 8.0 | 12.1 |
| Power a third cheaper | 3.5 | 5.1 | 8.4 | 10.3 |
| Power a third dearer | 1.7 | 2.8 | 4.0 | 8.5 |

**Limits**
- A cost curve is not a timetable. Slow and costly steps may have to start before cheap ones (Vogt-Schilb and others, 2018).
- The curve starts from today's work, all on diesel. It is not set against what current settings would do.
- A company's curve holds the sites it operates, in full, whatever share it owns.
- Lost output is counted as revenue, as Tom asked. That is right for an owner and high for the economy, because much of the ore or coal is only sold later. The test with no lost output shows the effect.
- Emissions from making renewable diesel, building machines or supplying gas are left out.
- Supply limits on trucks and grid connections are not in the curve. They are in the paths. Every site pays the market price for renewable diesel, which assumes sites switch over time. If all of them switched at once in an early year, it would cost more.
- Contracts that match a site's use with certificates, such as BHP and Mitsubishi's with CleanCo, do not lower the emission rate here, because they were sized for today's use.
- Grid factors after 2026 are judgement outside NSW and Queensland. The projections report would not open.

### What was found at each site

27 searches in December 2026 covered 160 sites that burn 90% of diesel at named sites. They looked for vehicle counts, power supply, contracts, haul facts and emission projects. 01_evidence/site_energy_evidence.csv holds 1,106 facts at 129 sites, each with a link. 01_evidence/site_power.csv sums up the supply at 76 sites.

| Finding | Detail |
|---|---|
| Fortescue | 1,320 MW of solar and 133 MW of wind being built on its own network. Iron Bridge alone may use about 940 GWh a year, against 121 in KILN |
| Rio Tinto | Own network on four gas stations. All output of a 75 MW solar farm contracted for 30 years from about 2028 |
| BHP iron ore | Gas station of 198 MW, with 63 MW more gas approved. Wind and solar only studied |
| Super Pit | 25-year contract for 256 MW of wind, 138 MW of solar and a 300 MWh battery |
| BHP and Mitsubishi coal | Power matched to wind, solar and hydro for all forecast demand from 2026-27 |
| Remote gold and lithium mines | Bellevue 84%, Kathleen Valley 80%, Jundee 56% and Agnew 54% wind and solar |
| Prices | No contract price for power, gas or diesel was found at any site |
| Abatement cost | No owner gives a cost per tonne for vehicles, except Whitehaven's figure of over $1,000 for renewable diesel |

KILN's electricity looks too low at several sites: Iron Bridge, Gruyere (0 GWh, plan 271 to 293), Pilgangoora, Gudai-Darri, Ravensworth, Boddington, Weipa, Gove and Groote Eylandt. The KILN owner should check them.

### Known weaknesses, in order of effect

1. Diesel is held near today's price, $1.85 a litre. At 2025 prices, $1.55, 2050 is 6 Mt higher. At $2.50 it is 12 Mt lower. SERVO holds the same price, so both should move together.
2. Long trips take their share from SERVO, still below CSIRO's work for the Climate Change Authority. With chargers wherever needed, 2050 is 9 Mt lower. The rerun is on a copy and Tom has not reviewed it.
3. Work that suits a battery on farms and among mine support machines is judgement. The Advisian study for DCCEEW should replace part of it.
4. Days of output lost at a mine is judgement and counted as revenue.
5. The share of mine diesel burnt by haul trucks rests on a 2012 survey of coal mines and one mine report.
6. Truck uptake after 2030 is well above the government's 2025 projection. Its 2026 edition is out but has not been read.
7. Engines do not get more efficient, work at named sites is flat, and power supply is assumed to arrive on time.
8. Many figures from the December 2026 search were read through a tool that returns extracts, not whole pages. Check a figure against its source before quoting it.

### Carbon and fuel tax: the starting economics

- The fuel tax credit for off-road use is 53.7 cents a litre from 3 August 2026. That equals about $198 per tonne of CO2-e, so removing it would act like a carbon price of that size on diesel.
- A carbon credit price of about $38 per tonne adds only about 10 cents a litre. The 2026-27 cost containment price of $87.72 would add about 24 cents.
- For Safeguard sites the carbon value applies whether a site is above or below its baseline, because cutting diesel either avoids buying units or can earn Safeguard credits.

On these numbers, fuel tax credit reform is a far larger lever than current carbon prices. This is arithmetic on current settings, not a forecast.

## 6. Policy levers

| Lever | Parameter it changes |
|---|---|
| Fuel tax credit cap, phase-out or reinvestment condition | Diesel price, by company and year |
| Safeguard decline rate after 2030 | Baseline and carbon value |
| Safeguard threshold below 100,000 t | Which sites face a carbon value |
| Limits or discounts on offset use | Value of onsite cuts relative to offsets |
| Cost containment price | Ceiling on carbon value |
| Grants, tax incentives, concessional finance | Capital cost or hurdle rate |
| Renewable fuel mandate or production support | Renewable diesel price and supply |
| Non-road engine or zero-emission purchase standards | Options allowed for new purchases |
| Common-user grid, charging or rail infrastructure | Infrastructure cost and lead time |
| Mine approval conditions | Options allowed at new and extended mines |

The Safeguard decline rate is 4.9% a year to 2030, with an indicative 3.285% after that. The post-2030 settings are under review, so they are scenario inputs, not constants.

**Outputs for each policy run:** years brought forward by asset class, emissions cut, diesel avoided, public cost per tonne, private cost, and new electricity demand. Each lever is run alone and in combination, because effects overlap.

## 7. Connecting to SERVO and KILN

### Who owns what

| Activity | Owner | Others |
|---|---|---|
| Off-road plant, private rail, generators and pumps | Onsite | |
| Road freight to and from sites | SERVO for technology and public charging | Onsite supplies site freight demand and may also count it |
| Process heat, boilers and other fixed energy | KILN | |
| Grid headroom and connection | KILN data | Onsite and SERVO both draw on it |

Double counting of road freight between Onsite and SERVO is allowed, as you asked, but every such row carries an `overlap_group` so it is counted once in any total. SERVO excludes hydrogen (A-001). For shared road freight, SERVO's technology result stands; hydrogen stays available for off-road assets and private rail.

KILN covers NPI sites, so the NPI facility number is the join between Onsite and KILN. The matching table is built: 219 of 228 CER facilities, with 97% of their emissions, link to an NPI record (02_processed/cer_npi_crosswalk.csv). The nine without a record are gas pipe networks (4), truck and haul road operations (3), a shipping fleet and an airline. KILN does not count vehicle or generator diesel (Tom, 22 Dec 2026), so all of it belongs to Onsite.

Matching is not one to one, for four reasons:
- **Different reporters.** CER lists the company that controls the facility; the NPI often lists the owner or brand under another name.
- **Different boundaries.** One CER facility can be many NPI records. Aurizon has 26 and the Dampier to Bunbury pipeline 49.
- **Different purposes.** CER covers large greenhouse emitters. The NPI covers 93 pollutants above set thresholds, so trucks and ships on public routes are left out.
- **No shared number.** Neither list carries the other's identifier, so matching relies on names and locations.

SERVO runs on calendar years and CER data on financial years. Onsite calculates in financial years, then converts for SERVO and the ledger: calendar year 2025 is half of 2024-25 plus half of 2025-26.

### Shared site ledger

Each model writes rows to one table. No model reads another's internals. 02_processed/site_ledger.parquet holds Onsite's rows for 1,033 sites, six years and eight policy runs, and KILN's heat and electricity for 2,397 sites. KILN's rows stay at today's level while a site is open, because KILN has not supplied a yearly path. For SERVO, 02_processed/paths_areas.parquet gives business vehicles by SA2, year and fuel.

**SERVO's part.** SERVO models trips between regions, not sites, so it has no site rows. Its electric share of truck kilometres (rerun on a copy, 24 December 2026) sets the share for trucks beyond 100 km of base. By 2050 that is 5% for articulated and 29% for rigid trucks without new policy, and 34% and 56% with its program. In Tom's own run of 22 December it was 6% and 8%, and 20% and 13%.

| Field | Meaning |
|---|---|
| site_id, npi_facility_id, sa2_code_2021, calendar_year, scenario | Keys. NPI matches KILN; SA2 matches SERVO and Recon |
| source_model | onsite, servo or kiln |
| activity, energy_carrier | Such as haulage, diesel |
| energy_tj, peak_mw, emissions_t | Quantities |
| emission_scope | Site scope 1, site scope 2, or off-site |
| overlap_group | Links rows that describe the same activity |
| confidence, low, high | Used when reconciling |

### Emissions check

For each site and year, using scope 1 only:

    Onsite + KILN + SERVO (site-owned road trips only) - overlaps + process and fugitive
      must not exceed the site's estimated emissions

- In the base year, the ceiling is CER covered emissions, or an estimate for sites outside Safeguard.
- In later years, the ceiling is base emissions adjusted for production. All three models then apply their cuts to that same starting point.
- Off-site trips by outside carriers are not in a site's scope 1, so they are reported separately and never forced under the ceiling.
- If the total is too high, rows shrink in proportion to their uncertainty, so well-evidenced figures move least. Any change over 10% is flagged rather than hidden.
- If the total is too low, the gap is reported as unexplained. It is not spread across the models.

### First test with KILN

KILN's site register (21 Dec 2026, 3,558 sites) arrived and joins on the NPI facility number: 2,448 of its sites are in this model. The other 1,110 did not report to the inventory in 2024-25 or are KILN additions.

At 155 Safeguard sites where the test is independent, vehicle diesel plus KILN heat goes over reported emissions by more than 2% at 17. Causes to check include heat at full output against a year of lower output (Darwin LNG, Qenos), shared cogeneration (Pinjarra) and coal used as a chemical input (steel, smelting). KILN heat was converted with one main fuel and 80% efficiency (OT-015), so this is a screen. KILN cannot export fuel or emissions by site (Tom, 22 Dec 2026), so it stays one.

Metal mines are not a fair test, because their diesel was worked out from the same emissions.

**By year.** The test now runs to 2050 on the shared table, for the 143 fair sites with rows from the models (02_processed/limit_test.csv). The same 17 sites are over in every year and no new one goes over. They stay over because KILN's heat is held flat.

**Power.** At 5 of 90 sites with a KILN figure and over 1 GWh of charging, charging in 2040 would use more power than the whole site does now. By 2050 it is 15 of 91 (02_processed/power_test.csv, low confidence).

**Electricity.** Replacing off-road diesel at the 92 open-cut mines with batteries would need about 20 to 33 TWh a year, against 7.7 TWh of current use in KILN, or up to 4.3 times (OT-016, low confidence). The high figure takes diesel engines as 40% efficient; the low figure uses 24%, measured from tank to wheel.

### Iteration

1. Onsite sends freight demand to SERVO and site power demand to KILN.
2. SERVO returns the electric share of road freight and charging load at the site.
3. KILN returns its load and remaining grid headroom.
4. Onsite reruns with that headroom. Repeat until site power and emissions each move by less than 1%, to a maximum of 10 rounds.

Where the three compete for the same grid headroom, a stated allocation rule is needed. Proposed default: earliest need first, then lowest cost per tonne avoided.

## 8. Build stages

| Stage | Content | Done when |
|---|---|---|
| 1. Diesel baseline | CER table, gas method, back-tests | Built; needs your review |
| 2. Fleet evidence | Counts for the 20 largest diesel sites, then the rest of wave 1 | In progress. Done when the diesel balance closes at each of the 20 |
| 3. Pilot | Full decision method on contrasting sites | Four pilots were built, then replaced by the whole-mine decision at 92 mines. Done when a mining specialist agrees the results make sense |
| 4. Policy | Levers and scenarios across wave 1 | Built for every vehicle group: credit cap, carbon price, vouchers, a renewable diesel mandate, SERVO's highway program, and a seven-step net zero package |
| 5. Connection | Shared ledger with SERVO, then KILN | Onsite and KILN rows and SERVO's long-trip share are in. Done when KILN gives yearly paths and no site exceeds its emissions ceiling |
| 6. Expansion | NPI, networks, then all businesses | Started. Done when fuel matches national statistics by state and industry |

Suggested pilot sites: one Pilbara iron ore mine (Jimblebar), one large open-cut coal mine (Goonyella Riverside or Peak Downs), one off-grid gold mine using gas and diesel (Tropicana), one private rail system (Pilbara Rail Operations) and one port or alumina refinery.

**Dashboard.** `python -m onsite dashboard` writes the tables, and dashboard/ holds the page. Each site's vehicles are ranked as counted, partly counted, modelled, indicative, diesel only, or listed only. Run `python -m onsite vehicles`, `business`, `archetypes`, `mines`, `paths` and `macc` first. Sources for a site rank in this order: published fleet count, planning or derived count, published partial count, Safeguard gas data, published company diesel, inventory nitrogen oxides, model rules, KILN. Live page: https://claude.ai/artifact/KNMeAJzUB81tA2FtHK7DTY

## 9. Are the inputs confirmed?

01_evidence/input_register.csv lists 152 inputs or groups of inputs, each with a first and second source, whether they are independent, and the effect on results.

| Result | Inputs | High effect |
|---|---|---|
| Confirmed by two independent sources | 21 | 11 |
| Set by rule, so others can only repeat it | 5 | 2 |
| Second source rests on the same data or people | 11 | 4 |
| Sources differ | 41 | 22 |
| One source | 45 | 17 |
| Judgement | 29 | 9 |

Single published counts at 28 other sites are one line in the register.

By main source: 48 government or official, 54 company, industry or trade, 9 research papers, 4 Rennie models or team, 8 think tanks or consultants, and 29 judgement. Think tanks are used as cross-checks where a better source exists. The one that still matters most is the Pilbara power price.

The differences that matter most are mining diesel (7,763 to about 9,600 ML, with the ABS at 11,632), diesel engine efficiency, fuel use and distance for articulated trucks, diesel at 29 sites, diesel per haul truck, and nitrogen oxides per ML.

## 10. Main risks

- **Generators inside the diesel total.** Remote sites may burn much of their diesel for power, which would overstate trucks. Five sites are now corrected, Weipa only in part. Gove, Groote Eylandt, Onslow and Binduli need a figure.
- **Published factors versus site methods.** The gas method assumes default factors. Sites using other methods will be misread.
- **Emission factors.** The rail and heavy road split was inferred from operator data, and all four rows need checking against the official workbook.
- **Mine life.** The largest uncertainty at a single mine. 36 of 95 coal mines have no end date here, and the two official coal outlooks differ widely.
- **Days of output lost.** Rests on judgement alone. Without new policy, 60% of large mine haulage is electric by 2050 at 5 days, 37% at 20 and 3% at 60.
- **Mine type list.** The underground and mixed lists were set from general knowledge and need review. They now decide the fleet at 64 sites.
