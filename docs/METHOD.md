# Onsite transport model: method

Version 0.2, 22 Dec 2026. Approach agreed by Tom on 22 Dec 2026. Owner: Tom Wood. Built with Claude.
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
- **Underground coal:** not reliable, because N2O from flaring and gas engines can look like diesel. These need site evidence.
- **Refineries, smelters, gas plants, ports and airports:** not suitable, because process fuels dominate. These need the bottom-up method in section 3.

### Back-tests

| Test | This method, 2024-25 | Published | Gap |
|---|---|---|---|
| BHP Mitsubishi Alliance, 4 mines | 600 ML | 595 ML (IEEFA estimate) | +1% |
| Stanmore, 3 mines | 199 ML | 196 ML (IEEFA estimate) | +2% |
| Rio Tinto Pilbara mines and rail | 925 ML | 849 ML in 2023-24 (Climate Energy Finance estimate) | +9%, different year |
| Open-cut coal, 48 facilities | 3,701 ML | 3,970 ML for all coal mining (IEEFA) | Consistent, narrower coverage |

The published figures are analysts' estimates, not metered data, and may share inputs with the CER data. They are a strong consistency check, not proof.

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

Next build: hours and burn rates carry ranges by equipment class. Known counts are fixed, and unknown counts are adjusted as little as possible from commodity-typical ratios until the balance closes. If it cannot close within the ranges, the site is flagged for review.

**Activity cross-check.** Material moved (ore plus waste), haul distance and strip ratio should imply a similar truck count.

**What the code does today.** Evidence is used where it exists. Elsewhere, a rule of one haul truck per 1.76 ML of off-road site diesel applies, range 1.43 to 2.07.

The rule is calibrated on eight mines with whole-fleet counts (seven stated, one from a planning document): Roy Hill, Hunter Valley Operations, Boggabri, Wilpinjong, Mt Arthur, Blackwater, Daunia and Boddington. Predicting each mine from the other seven gives errors between -22% and +19%.

Support plant uses ratios from Hunter Valley Operations, Boggabri and Mt Arthur: about 0.36 dozers, 0.17 excavators, 0.11 graders and 0.10 water carts per haul truck.

| Open-cut Safeguard mines (92) | Low | Central | High |
|---|---|---|---|
| Haul trucks | 3,206 | 3,740 | 4,539 |
| Dozers | 830 | 1,356 | 2,118 |
| Excavators and shovels | 403 | 651 | 1,008 |
| Graders | 243 | 389 | 618 |
| Water carts | 236 | 379 | 595 |
| Drills | 208 | 330 | 515 |
| Service trucks | 173 | 280 | 450 |
| Wheel loaders | 135 | 230 | 362 |

Lows and highs are summed across sites, so the true national range is narrower.

**Evidence coverage.** Fifteen of the 92 mines have direct truck evidence: nine counts and six stated minimums. The other 77 are modelled.

**Independent checks, not used in the calibration**

| Group | Modelled trucks | Published |
|---|---|---|
| Rio Tinto Pilbara, 10 facilities | 381 (317 to 469) | 430 across all 17 mines, 2023 |
| BHP Pilbara, 4 facilities | 266 (226 to 327) | About 300, 2022 |
| Fortescue, 5 facilities | 317 (271 to 390) | More than 300 battery replacements planned by 2030 |

BHP also states about 500 ML of diesel a year at its Pilbara mines and 190 ML in rail. The gas method gives 511 ML and 203 ML for 2024-25.

**Known weaknesses**
- Counts range from 2018 to 2026, but diesel is for 2024-25.
- Truck size is not yet modelled. A 90 t and a 360 t truck count the same.
- Support ratios come only from NSW coal mines.
- Electric shovels and draglines are not in the counts for every site.
- Light vehicles, buses, lighting towers, generators and pumps have no usable evidence yet and are not estimated.
- Underground mines are not estimated.

**Sites without a usable gas signal**

| Site type | Activity driver | Main assets |
|---|---|---|
| Container and bulk ports | Containers lifted, tonnes | Straddle carriers, reach stackers, terminal tractors, loaders |
| Airports | Aircraft movements | Tugs, belt loaders, ground power units, buses |
| Manufacturing, smelters, refineries | Output, floor area, jobs | Forklifts, loaders, slag and ladle carriers, yard trucks |
| Warehouses and logistics | Floor area, throughput | Forklifts, yard tractors |
| Quarries, landfill, waste | Tonnes | Loaders, articulated trucks, compactors |
| Underground mines | Tonnes, depth | Loaders, 40 to 65 t trucks, personnel carriers |

## 4. Expanding the site list

| Wave | Sites | Main sources |
|---|---|---|
| 1 | Safeguard mines, rail and road freight | CER table, done for diesel |
| 2 | Remaining Safeguard sites | CER table plus activity drivers |
| 3 | National Pollutant Inventory (NPI) sites | NPI facilities, reports and emissions files |
| 4 | Other mines, quarries, ports, airports, intermodals | Geoscience Australia, state mine registers, port and airport statistics |
| 5 | All other businesses, by SA2 rather than by site | ABS business counts, Recon jobs and floorspace |

The NPI adds coordinates and industry codes. Reported oxides of nitrogen may also give a second estimate of diesel use, to be tested on wave 1 sites where the answer is known.

Every site gets a permanent `site_id`, separate from CER and NPI identifiers, with a matching table. One physical site can hold several facilities (Solomon mine and Solomon power station, for example), so the hierarchy is site, facility, asset group.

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

**Step 1. Is there a decision this year?** Triggers are end of life, engine rebuild, fleet expansion, mining contract renewal, or a policy obligation. Early retirement is allowed only if the full cost of a new option beats the running cost alone of the old asset.

**Step 2. Which options are possible?** Each must pass every gate:
- commercially available in that class and year
- enough mine or site life left to use the asset and infrastructure
- physically suited to the site (ramp, depth, duty, climate)
- power or fuel available by then, using KILN headroom and connection lead time
- within manufacturer supply limits for Australia

**Step 3. What does each cost?** Annualised cost per unit of work:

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

**Step 5. How much switches?** Option shares follow a logit on cost, so near-equal options split and clear winners dominate. A learning limit then caps the pace, such as trial, first fleet, full roll-out. Company commitments enter as a separate scenario, never as a base-case fact.

**Step 6. Update the site.** Roll stock, fuel, electricity and emissions forward a year, then repeat.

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

KILN covers NPI sites, so the NPI facility number is the join between Onsite and KILN. The first task once NPI data arrives is a matching table from CER facility to NPI facility, because names and boundaries differ. The matching table must also record whether KILN already counts any site diesel, so it is not claimed twice.

SERVO runs on calendar years and CER data on financial years. Onsite calculates in financial years, then converts for SERVO and the ledger: calendar year 2025 is half of 2024-25 plus half of 2025-26.

### Shared site ledger

Each model writes rows to one table. No model reads another's internals.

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
| 3. Pilot | Full decision method on 5 contrasting sites | Results make sense to a mining specialist |
| 4. Policy | Levers and scenarios across wave 1 | Each lever moves results in the right direction |
| 5. Connection | Shared ledger with SERVO, then KILN | No site exceeds its emissions ceiling |
| 6. Expansion | NPI, then all businesses | Fuel totals match national energy statistics |

Suggested pilot sites: one Pilbara iron ore mine (Jimblebar), one large open-cut coal mine (Goonyella Riverside or Peak Downs), one off-grid gold mine using gas and diesel (Tropicana), one private rail system (Pilbara Rail Operations) and one port or alumina refinery.

## 9. Main risks

- **Generators inside the diesel total.** Remote sites may burn much of their diesel for power, which would overstate trucks.
- **Published factors versus site methods.** The gas method assumes default factors. Sites using other methods will be misread.
- **Emission factors.** The rail and heavy road split was inferred from operator data, and all four rows need checking against the official workbook.
- **Mine life.** Often decides the answer and is uncertain. It needs low, central and high cases.
- **Mine type list.** The underground list was set from general knowledge and needs review.
