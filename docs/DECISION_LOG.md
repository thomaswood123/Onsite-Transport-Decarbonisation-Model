# Onsite transport model: decision and session log

## Decisions

| ID | Date | Decision | Status |
|---|---|---|---|
| OD-01 | 22 Dec 2026 | Start with Safeguard facilities, then expand towards all businesses | Agreed, Tom |
| OD-02 | 22 Dec 2026 | Scope: mobile plant, site light vehicles and buses, private rail and ore haulage, diesel generators and pumps | Agreed, Tom |
| OD-03 | 22 Dec 2026 | Road freight may be counted in both Onsite and SERVO; the two iterate | Agreed, Tom |
| OD-04 | 22 Dec 2026 | Onsite, SERVO and KILN outputs must reconcile and not exceed estimated site emissions | Agreed, Tom |
| OD-05 | 22 Dec 2026 | All technologies considered, including hydrogen | Agreed, Tom |
| OD-06 | 22 Dec 2026 | Public data only | Agreed, Tom |
| OD-07 | 22 Dec 2026 | Estimate site diesel from the published gas split | Agreed, Tom |
| OD-08 | 22 Dec 2026 | Calculate in financial years, matching CER data; convert to calendar years for SERVO and the shared ledger. SERVO is calendar years (Tom) | Conversion proposed |
| OD-09 | 22 Dec 2026 | Shared site ledger as the only link between models | Proposed |
| OD-10 | 22 Dec 2026 | SERVO's technology result stands for shared road freight | Proposed |
| OD-11 | 22 Dec 2026 | Follow SERVO conventions: Python, assumptions register, SA2 2021 keys, data outside git | Proposed |
| OD-12 | 22 Dec 2026 | KILN covers National Pollutant Inventory sites, so the NPI facility number is the join to KILN | Coverage from Tom; join proposed |
| OD-13 | 22 Dec 2026 | Audience: Tom for now, then government, mining clients and investors | Agreed, Tom |
| OD-14 | 22 Dec 2026 | Repository: thomaswood123/Onsite-Transport-Decarbonisation-Model | Live |
| OD-15 | 22 Dec 2026 | Stated counts override the model; stated partial counts act as a minimum | Proposed |
| OD-16 | 22 Dec 2026 | Expand to all inventory sites, named networks such as Coles and Woolworths, and small business | Agreed, Tom |
| OD-17 | 22 Dec 2026 | Four layers that add to national fuel statistics, with no activity in two layers | Proposed |
| OD-18 | 22 Dec 2026 | Use fugitive NOx for diesel where the CER method cannot | Proposed |
| OD-19 | 22 Dec 2026 | Small businesses are modelled as statistical businesses by SA2, industry and size, never as named people or firms | Proposed |
| OD-20 | 22 Dec 2026 | The site is the unit of analysis. SA2 is used only for control totals and links to other models | Agreed, Tom |
| OD-21 | 22 Dec 2026 | KILN does not count vehicle or generator diesel, so Onsite owns all of it | Agreed, Tom |
| OD-22 | 22 Dec 2026 | Place construction at building sites, trades where vehicles are garaged, farms on farmland | Proposed |
| OD-23 | 22 Dec 2026 | Home-based businesses are shown only as area totals | Proposed |
| OD-24 | 22 Dec 2026 | Store supply over 1,500 km round trip is reported apart from other trips, because mode and load are unknown | Proposed |
| OD-25 | 22 Dec 2026 | Businesses not on the map are placed at random in mesh blocks of the right type. Their positions are statistical and must be labelled so | Proposed |
| OD-26 | 22 Dec 2026 | Mining diesel closes to the energy statistics, not the higher ABS Energy Account figure. Fuel tax credits (about 9,100 ML) and Grattan (8,052 ML) now support the lower group, and the ABS figure is the outlier | Proposed, was open |
| OD-27 | 22 Dec 2026 | Sources are ranked in one fixed order at every site; the best one sets the figure and the rest are checks | Proposed |
| OD-28 | 22 Dec 2026 | KILN heat is tested against reported emissions as a screen only. KILN cannot export fuel or emissions by site (Tom) | Agreed by default |
| OD-29 | 22 Dec 2026 | The vehicle census sets road vehicle counts. Recon sets growth in economic activity, and so in vehicles | Agreed, Tom |
| OD-30 | 22 Dec 2026 | Turn site diesel into vehicle counts at every named site | Agreed, Tom |
| OD-31 | 22 Dec 2026 | Use the rules in config/fleet_rules.yaml, and label the results indicative until tested | Proposed |
| OD-32 | 22 Dec 2026 | Give no vehicles to sites whose diesel most likely runs generators, rigs or ships | Proposed |
| OD-33 | 22 Dec 2026 | Whether coal mine fleets should follow Recon's coal output, which reaches 2.2 times its 2026 level by 2051 | Closed by OD-59: they do not |
| OD-34 | 22 Dec 2026 | OpenStreetMap stays the base list; Overture Maps adds places it lacks and an industry where it has none | Proposed |
| OD-35 | 22 Dec 2026 | Small trades and consultants away from other businesses are counted by area, never listed at an address | Proposed |
| OD-36 | 22 Dec 2026 | Overture Maps cannot set how many businesses there are. Each industry is held to the ABS count, best-supported places first | Proposed |
| OD-37 | 22 Dec 2026 | Every business premises gets the typical fleet for its kind, size and state, labelled as modelled. It is never shown as that business's own count | Proposed |
| OD-38 | 22 Dec 2026 | Utes and vans are 59% business-run, from the share of their travel that is for business | Proposed |
| OD-39 | 22 Dec 2026 | Every input needs two independent sources where they exist. The register states plainly where they do not | Agreed, Tom; wording proposed |
| OD-40 | 22 Dec 2026 | Boggabri uses its December 2022 count of 61 trucks, not 49 from 2021. The truck rule moves from 1.76 to 1.72 ML | Proposed |
| OD-41 | 22 Dec 2026 | Yearly distance for utes, vans and buses is cut to match national fuel by vehicle type | Proposed |
| OD-42 | 22 Dec 2026 | Twenty transport moves in eight archetypes, grouped by where and when a vehicle can take on energy | Proposed |
| OD-43 | 22 Dec 2026 | Pilot the decision step on Jimblebar, Goonyella Riverside, Tropicana and city store runs, before other sites | Agreed, Tom |
| OD-44 | 22 Dec 2026 | Buyers compare the yearly cost of the same work at their own required return. Near-equal costs split the choice | Proposed |
| OD-45 | 22 Dec 2026 | Fuel tax credit cap tested at $35 million a corporate group, as the Grattan Institute proposes | Proposed |
| OD-46 | 22 Dec 2026 | Results are shown with a likely range from random draws, never as one number alone | Proposed |
| OD-47 | 22 Dec 2026 | Haul trucks burn 44% of surface mine diesel, not 50%. Grattan (44%) and Duralie mine (43%) agree. Range 35 to 60% | Replaced by OD-78 |
| OD-48 | 22 Dec 2026 | Battery supply ramps up over 10 years along an S-curve, range 4 to 16. It was four years by judgement; Grattan uses about 16 | Proposed |
| OD-49 | 22 Dec 2026 | Bengalla uses the 53 trucks in its 2023 noise plan. The truck rule moves from 1.72 to 1.69 ML | Proposed |
| OD-50 | 22 Dec 2026 | Fortescue's plan for 300 battery trucks by 2030 is counted as delivered, with a case that leaves it out | Proposed |
| OD-51 | 22 Dec 2026 | Mines with no known end date draw their life from national reserve and resource lives by mineral. Mines that end are not replaced | Proposed |
| OD-52 | 23 Dec 2026 | Every vehicle group gets a yearly path from the same decision step, with diesel, battery, hydrogen and renewable diesel as options | Proposed |
| OD-53 | 23 Dec 2026 | Trolley lines are shown as a break-even cost only, until a public cost is found | Proposed |
| OD-54 | 23 Dec 2026 | Work at named sites stays at today's level. Road vehicles grow with Recon | Proposed |
| OD-55 | 23 Dec 2026 | A 10% renewable diesel mandate from 2028 to 2035 is tested as a fourth policy | Proposed |
| OD-56 | 23 Dec 2026 | Fixed charging, battery swap and plug-in hybrid are all considered | Agreed, Tom |
| OD-57 | 23 Dec 2026 | Each option carries the revenue a site loses while it converts | Agreed, Tom; days and values proposed |
| OD-58 | 23 Dec 2026 | Renewable diesel costs $3.50 a litre. Taken as flat, delivered to site, with the same excise and credit as diesel | Price from Tom; reading proposed |
| OD-59 | 23 Dec 2026 | Sites shut over time. Coal follows published end dates and a demand path half way between the government's two outlooks, and is not replaced. This settles OD-33 and replaces part of OD-51 and OD-54 | Closures agreed, Tom; path proposed |
| OD-60 | 23 Dec 2026 | Mines closed to fit coal demand are picked at random and shown as a chance of being open, never as a forecast | Proposed |
| OD-61 | 23 Dec 2026 | Road trucks are split at 100 km from base. SERVO's electric share stands beyond that | Proposed, follows OD-10 |
| OD-62 | 23 Dec 2026 | SERVO's highway program is run as a fifth policy, at SERVO's cost | Proposed |
| OD-63 | 23 Dec 2026 | A mine converts as a whole site, so lost output falls on the whole mine. This replaces the truck-by-truck choice in OD-43 to OD-50 and the days in OD-57 | Agreed, Tom |
| OD-64 | 23 Dec 2026 | A conversion loses 20 days of the mine's output, range 5 to 60, and pays for shared site works | Proposed |
| OD-65 | 23 Dec 2026 | Support machines at open cuts can plug in only once the site has converted, and their saving counts towards the choice | Proposed |
| OD-66 | 23 Dec 2026 | Underground mines, trains, depots and road fleets are still decided vehicle by vehicle | Proposed |
| OD-67 | 23 Dec 2026 | Queensland coal mines left off the government's list of plans past 2050 are taken to end by 2050 | Proposed |
| OD-68 | 24 Dec 2026 | Think tanks and consultants are used only as cross-checks where a government, company or research source exists | Follows Tom's preference, 24 Dec 2026 |
| OD-69 | 24 Dec 2026 | Trucks start with the hardest-working third and are sold on, matched to Austroads data on old trucks | Proposed |
| OD-70 | 24 Dec 2026 | Electric truck prices start 40% (rigid) and 60% (articulated) above diesel, down from 62% and 87% | Proposed |
| OD-71 | 24 Dec 2026 | A battery haul truck costs $9.3 million, from Fortescue and Liebherr's contract, down from $10.5 million | Proposed |
| OD-72 | 24 Dec 2026 | Buyers differ half as much by 2045 as now, set to CSIRO's long run range for electric truck sales | Proposed |
| OD-73 | 24 Dec 2026 | The efficiency standard for cars, utes and vans is counted in current settings and held flat after 2029 | Proposed |
| OD-74 | 24 Dec 2026 | Net zero means tailpipe and site engine emissions; fuel and power supply emissions sit outside | Proposed |
| OD-75 | 24 Dec 2026 | The net zero package uses renewable diesel for all fuel left in 2050, with land credits shown as the alternative | Agreed by Tom, 24 Dec 2026 |
| OD-76 | 24 Dec 2026 | Mine end dates come from approvals, owners or reserves. A date from reserves is a floor, so the high end is 6 to 12 years later | Proposed |
| OD-77 | 24 Dec 2026 | SERVO is rerun on a copy with this model's truck prices and with new trucks doing most of the kilometres. Its results replace the 22 December run here. Tom's SERVO files are not changed | Rerun agreed by Tom; the truck age change is proposed |
| OD-78 | 24 Dec 2026 | Haul trucks burn 53% of surface mine diesel (42 to 62%), up from 44%, from the NSW government survey of 58 coal mines | Proposed |
| OD-79 | 24 Dec 2026 | Electric truck sales start in 2027 to 2029, to match sales under 1% in 2026 | Proposed |
| OD-80 | 24 Dec 2026 | Electric farm, building and mine support machines cost 70 to 100% more than diesel, up from 40 to 55%, and fewer jobs suit them | Proposed |
| OD-81 | 24 Dec 2026 | Diesel stays at $1.85 a litre, as in SERVO. $1.55, the price in 2025, is tested | Tom to choose |
| OD-82 | 24 Dec 2026 | The company view puts each site under its operator, shows whole-site figures, and leaves out leaked documents | Proposed |
| OD-83 | 25 Dec 2026 | Published fleet lists replace the truck rule at ten more large mines. Of 92, 24 now use a count or plan (was 14) and 17 a minimum (was 16). Rule moves from 1.69 to 1.65 ML a truck, on 13 mines | Proposed |
| OD-84 | 25 Dec 2026 | Metal mines take their mix of other machines from Rio Tinto's own Pilbara table and Boddington's plan. Coal mines use 11 fleet lists, not three | Proposed |
| OD-85 | 25 Dec 2026 | Diesel that sources say runs generators is taken off before machines are counted, at five sites | Proposed |
| OD-86 | 25 Dec 2026 | Prices of haul trucks, hybrid kits and chargers follow truck payload at 17 mines where it is known | Proposed |
| OD-87 | 25 Dec 2026 | The Super Pit runs to about 2050 (was 2034), on the company's statement of August 2026 and a 25-year power contract. It has 63 trucks | Proposed |
| OD-88 | 25 Dec 2026 | Abatement cost is worked out for every option at every named site, for the economy and for the owner, net of emissions from the power used. No carbon price is in either | Proposed |
| OD-89 | 25 Dec 2026 | Contracts that match today's power use with wind and solar do not lower the emission rate of new charging load | Proposed |
| OD-90 | 25 Dec 2026 | A machine's price follows the fuel it burns, so a few large machines are not costed as small ones. Trucks in small pits cost $3.3 million, not $1.8 million | Proposed |
| OD-91 | 25 Dec 2026 | Battery machines at mines, yards and railways pay for replacement batteries. Battery trains cost twice a diesel locomotive in 2026 (was 1.5 times). Added prices fall 3% a year (was 4 to 5%), close to CSIRO | Proposed |
| OD-92 | 25 Dec 2026 | On the cost curve, the first step at a site is the one that saves the most dollars. Options that give back more than half of their cut through power are left out | Proposed |
| OD-93 | 25 Dec 2026 | The battery haul truck price keeps falling at 1.5% a year. CSIRO's battery path supports about half of that, and at 0.7% almost no large mine converts by itself by 2050 | Tom to choose |
| OD-94 | 25 Dec 2026 | Renewable diesel no longer holds $3.50. Five billion litres a year come from fats and oils, imports included, and the rest is made here by AtJ and FT at CEFC costs. Replaces the flat price of 23 December | Set by Tom |
| OD-95 | 25 Dec 2026 | Every buyer pays the cost of the dearest litre in use, on a path to net zero in 2050. A site is charged the average price over the years ahead, up to 15 | Proposed |
| OD-96 | 25 Dec 2026 | The gap between the cost of making fuel and its price at site is the one that brings fuel from fats to $3.50, for every source. It is less than excise alone | Tom to check |

## Session log

### Session 1, 22 Dec 2026
- Read the SERVO repository. No KILN repository was found under Tom's account.
- Loaded the 2024-25 CER facility table and built the diesel method, with back-tests.
- Wrote METHOD.md v0.1.
- Next: Tom reviews the method and the underground mine list; collect fleet evidence for the 20 largest diesel sites.

### Session 2, 22 Dec 2026
- Repository live. Fleet evidence table, contractor table and fleet module added.
- Truck rule recalibrated from eight whole-fleet counts: 1.76 ML per truck, replacing 1.9.
- Checked against Rio Tinto, BHP and Fortescue Pilbara totals.
- Next: Tom downloads files in DOWNLOADS.md and completes 01_evidence/mine_type_review.csv; Claude continues with the 77 modelled sites, truck size classes, underground fleets and light vehicles.

### Session 3, 22 Dec 2026
- NPI loaded; 184 of 228 CER facilities matched. NOx method built and calibrated.
- Economy layer built by SA2. National diesel balance reaches 97%.
- Literature checks added. First supermarket estimate made.
- Next: SA2 boundaries, store locations and business counts (DOWNLOADS.md), then supermarket routes and the small business layer.

### Session 4, 22 Dec 2026
- CER to NPI matches raised from 184 to 219 of 228. Earlier matching was too cautious.
- SERVO folder connected, read only. It supplies area boundaries, mesh blocks and the vehicle census.
- Named sites placed in SA2s. Method moved to site level.
- Next: load Overture Maps, OpenStreetMap, ABS business counts and ABS Energy Account; build the premises layer.

### Session 5, 22 Dec 2026
- ABS and OpenStreetMap files loaded. Store deliveries built for 2,174 stores and 32 centres, replacing the population placeholder.
- Premises layer built for all 2.81 million businesses: mapped, placed statistically, or home-based totals.
- Road fuel by industry moved to ABS Table 4. Found a large difference between official mining diesel figures.
- Fortescue and Telfer truck counts added. Telfer, Moolarben and Goonyella confirmed as open cut or mixed.
- Next: vehicles and fuel for each premises, Overture Maps when access arrives, then the decision step.

### Session 6, 22 Dec 2026
- KILN sample loaded and joined. First emissions limit test: 17 of 155 sites go over.
- Dashboard built: map, vehicle types, reconciliation, evidence ranking, site explanations and insights.
- Found that Recon holds 79% of the trucks in the vehicle census. SERVO and Onsite need one count.
- Next: vehicles and fuel for each premises, KILN overruns with Tom, fleets at the 41 sites that burn half the diesel.

### Session 7, 22 Dec 2026
- Diesel turned into vehicles at 853 more sites. The model now holds 30,556 vehicles at 975 sites, up from 10,003 at 122.
- 42 published counts added for quarries, small and underground mines, ports, rail and road haulage.
- Road vehicles moved to the 2026 census, with Recon growth to 2051.
- Dashboard updated with the new types, a test table and the growth outlook.
- Next: Tom reviews the underground and mixed mine lists; restate road diesel with census counts; vehicles for each other business premises.

### Session 8, 22 Dec 2026
- Overture Maps loaded. Mapped premises rise from 270,348 to 699,333, and manufacturers from 3,488 to 27,821.
- Overture lists over three times as many retail places as ABS counts, so 526,914 places were left out.
- Fixed a distance error that overstated north to south gaps by up to 75%. Store delivery kilometres fall 0.2%, and one repeated Woolworths store was merged.
- Next: vehicles and fuel for each premises, starting with manufacturing, wholesale and transport.

### Session 9, 22 Dec 2026
- Vehicles added for every business: 4.6 million road vehicles, 140,000 forklifts, 272,000 tractors and harvesters, 61,000 construction machines.
- Tested against the vehicle census by district, ABS fuel by industry, fleet surveys and registrations. Rigid trucks and utes place well; articulated trucks and very large fleets do not.
- Next: published counts for the largest fleets, then fuel by premises and the decision step.

### Session 10, 22 Dec 2026
- Input register built: 71 inputs, 11 confirmed by two independent sources, 16 where sources differ, 19 with one source.
- Changes from the check: Boggabri truck count, truck rule, bus and freight shares, distance for utes, vans and buses, and a range for mine electricity.
- Transport moves and archetypes added, with a bubble chart on the dashboard.
- Kinds of business are 35, not 36 as first written.
- Next: settle mining diesel, second sources for the 28 single-source fleets, and use the archetypes to set up the decision step.

### Session 11, 22 Dec 2026
- Decision step built and run on four pilots, with 17 new cost and timing assumptions (OT-020 to OT-036).
- Fuel tax credit cap, $88 carbon price and truck vouchers tested. The cap moves large mines most.
- Found that BHP bought 62 new diesel trucks for Jimblebar, and that Tropicana's open pit is planned to end in 2027.
- Levels come out above the Grattan Institute's national figures, so they are probably optimistic.
- Next: get truck prices, truck ages and power costs reviewed by someone in mining; add trolley and whole-site packages; then extend to all large mines.

### Session 12, 22 Dec 2026
- New public data found and used as tests: fuel tax credit claims, Grattan's mining figures, GlobalData machine counts, mine lives from Geoscience Australia, NSW consent dates, GenCost and Bengalla's fleet plan.
- Mine diesel, company diesel and truck totals hold up. Graders and wheel loaders look about a third too low.
- Decision step extended from four pilots to all 92 large open-cut mines, with 2,000 random runs and nine cases.
- Pilot results fell after OD-47 and OD-48. Jimblebar's 2040 battery share goes from 44% to 35%, and Goonyella's from 41% to 26%.
- Inputs ranked by how much of the uncertainty each causes. Truck ages come first for one mine; truck prices and the year of sale come first nationally.
- Next: truck ages and mine end dates for the largest mines, a haul truck price quote, and a check of mine owners.

### Session 13, 23 Dec 2026
- Decision step extended from haul trucks to all 20 kinds of work, with hydrogen and renewable diesel added.
- Yearly path built for 1,033 named sites and for business vehicles by SA2. Onsite's side of the shared table is done.
- Vehicle emissions fall 34% by 2050 on current settings and 48% with four policies.
- Electric road trucks come out about three times Grattan's figure without new policy, so they need the closest review.
- Next: split truck groups by distance, load SERVO and KILN rows into the shared table, then review with someone in freight.

### Session 14, 23 Dec 2026
- Battery swap and plug-in hybrids added to every vehicle choice, with revenue lost during conversion. Renewable diesel set at $3.50.
- Closures added for coal mines, other mines and coal power stations. Coal work falls to 61% of today's by 2040.
- Road trucks split by distance and use. Electric trucks in 2050 fall from 322,000 to 198,000, about twice Grattan's figure.
- KILN rows and SERVO's long-trip share are in the shared table. The limit test finds the same 17 sites over in every year.
- Correction: earlier notes said SERVO had no truck results. It has national results from 18 to 22 December 2026, now used here.
- Vehicle emissions fall 30% by 2050 on current settings (was 34%) and 44% with five policies (was 48% with four).
- Next: end dates for mines without one, days of output lost from someone who has run a conversion, and yearly paths from KILN.

### Session 15, 23 Dec 2026
- Tom pointed out that a mine must convert as a whole. The mine decision was rebuilt as one choice for the site, and the four pilots were retired.
- Large mines on batteries in 2050 fall from 45% to 3% of haulage on current settings, and from 70% to 66% with the credit cap.
- Vehicle emissions fall 24% by 2050 on current settings (was 30%) and 42% with five policies (was 44%). The credit cap now cuts 47 Mt (was 22).
- New output for each mine: the most days of output it could lose and still gain.
- End dates added for nine Queensland coal mines and nine large WA mines.
- Two faults were found and fixed before release: mines that gain by waiting were pushed to convert in 2050, and the truck price table stopped at 2050.
- Next: days of output lost from someone who has run a conversion, end dates for Rio Tinto's mines, and yearly paths from KILN.

### Session 16, 24 Dec 2026
- Tom asked why emissions fall so little, for a policy package that reaches net zero, and for a critical review with better sources than think tanks.
- Part of the slow fall was the model. Five corrections take 2050 emissions on current settings from 57.5 to 42.7 Mt, a fall of 44% from 2026 (was 24%). With five policies the fall is 58% (was 42%).
- Large mines on batteries in 2050 go from 3% to 47% of haulage on current settings, because of the lower battery truck price. Many mines sit near break-even, so this result is fragile.
- A seven-step package reaches net zero in 2050. Six steps of electrification leave 16.7 Mt and save $46 billion. Renewable diesel for the rest costs $144 billion and needs 5.7 billion litres a year.
- Inputs that rest mainly on think tanks or consultants fall from 20 of 136 to 8 of 139.
- Not read: the DCCEEW 2025 projections report and the Advisian mining study, which would not open.
- Next: rerun SERVO with the new truck prices, a diesel price path, and the Advisian study.

### Session 17, 24 Dec 2026
- Tom accepted renewable diesel for the last 17 Mt, agreed to rerun SERVO, asked for research to fill gaps, and asked for a view of what each company needs to do by asset.
- 24 searches covered mine lives, owners, fleets, company plans, costs, machines, transport and government figures.
- Large mines with an end date rise from 45 to 72 of 92. They burn 87% of large-mine diesel (was 66%). The end date still causes 62% of the doubt at one mine (was 65%).
- New dashboard tab, By company: 116 companies, 489 sites, and 177 public statements beside the model's list.
- 2050 emissions on current settings go from 42.7 to 41.9 Mt. With five policies they go from 31.6 to 29.3 Mt.
- SERVO rerun: electric share of all network kilometres in 2050 goes from 7% to 17% without new policy, and from 17% to 45% with its program. SERVO's queue formula fails above about 170 chargers at one site. The copy uses the same formula in a form that does not overflow. SERVO needs the same fix.
- Diesel is held at $1.85, which is close to the price after the 2026 shock. At 2025 prices, 2050 emissions are 7 Mt higher. Tom to choose.
- The government has mining fuel emissions falling 61% by 2040. This model has mine vehicles falling 34% by then. Not yet explained.
- Not found: end dates for Rio Tinto's single mines, days of output lost in a conversion, delivered power price to a Pilbara mine, fleet lists for most mines.
- One search agent opened a third-party copy of a South32 report after South32's site refused it. Nothing from that copy was used. The figures come from South32's own stock exchange filing.
- Next: Tom to download the listed files, choose a diesel price, and review the SERVO rerun.

### Session 18, 25 Dec 2026
- Tom asked for agents to look into each facility's vehicles, to collect site facts such as wind, solar and power contracts, and for what is needed to build an abatement cost curve for each site.
- 27 searches covered 160 sites that burn 90% of site diesel. They added counts at ten large mines and 1,106 facts at 129 sites. The first run on 24 December stopped at the account's usage limit and was finished on the 25th.
- Vehicles from a count or plan go from 14% to 19% of those at named sites. Large mines with any truck evidence go from 30 to 41 of 92.
- The rule gave 61 trucks at the Super Pit before the company's figure of 63 was found.
- Every count checked against GlobalData's national estimates moves closer: trucks 5,673 to 5,835 (against 5,994), graders 565 to 686 (868), wheel loaders 491 to 570 (747), excavators 881 to 913 (1,111).
- Emissions in 2050 on current settings go from 41.9 to 42.2 Mt, and with five policies from 29.3 to 29.4. Batteries at large mines in 2050 go from 58% to 54% of haulage.
- New dashboard tab, Cost of cutting. About 6 Mt a year could be cut in 2035 below the official value of a tonne, $157. Renewable diesel costs about $613 a tonne.
- Checked against the source by a second reading: truck counts at Bulga, Warkworth, Solomon, Foxleigh and Wilpinjong. Other figures were read once, through a tool that returns extracts.
- KILN's electricity looks too low at nine sites, listed in METHOD.md.
- Not found: any contract price, and fleet lists at most Rio Tinto, BHP and Queensland coal mines.
- MinRes budgeted $1.25 a litre for diesel and paid about $1.60 in September 2026. Whether that is after the tax credit is not stated, so the $1.85 question stays open.
- Next: Tom to download the listed documents and choose a diesel price; the KILN owner to check the nine sites.

### Session 19, 25 Dec 2026
- Tom asked for the cost curve by company and by year, and questioned the large negative costs.
- He was right. Most of the extreme values were errors in the model. The lowest cost goes from -$3,917 to -$299 a tonne, and the cut below zero in 2035 from 3.7 to 2.4 Mt a year.
- The rest comes from the diesel price. At $1.55 a litre only 0.7 Mt is below zero.
- The dashboard tab Cost of cutting now has a company list, a year slider from 2026 to 2050, a choice of diesel price, tonnes on offer by year, the cost of each way of cutting by year, and what makes up each cost.
- The corrected prices also run through the paths. Emissions in 2050 on current settings go from 42.2 to 44.7 Mt and with five policies from 29.4 to 31.0. Batteries at large mines in 2050 go from 54% to 37% of haulage.
- Sources added: California's review of cargo machines (September 2026), CSIRO's draft GenCost 2026-27, BloombergNEF's 2026 battery price survey, Fortescue's battery locomotives, and a lessons report to ARENA by BluVein.
- The documents Tom downloaded were not in the model folder or in Downloads on this computer, so none has been read.
- Next: the downloaded documents, the diesel price, and the yearly fall in the battery truck price.
- Tom asked what renewable diesel would have to cost at each site to justify electrifying. In 2035 the middle price is $2.36 a litre at large coal mines and $2.98 at iron ore mines. At $3.50, electrifying is the cheaper choice at 349 of 363 sites. It is on the Cost of cutting tab for every site and year.

### Session 20, 25 Dec 2026
- Tom asked to see the cost curve for a company and an asset, and for the renewable diesel price to rise as fats and oils are used up, with AtJ and FT made here filling the rest and competing with electrification.
- The Cost of cutting tab now shows both curves side by side. A company list and an asset list sit at the top, and selecting a block on the company curve opens that asset.
- Renewable diesel goes from $3.50 a litre in 2026 to $5.04 in 2040 and $5.02 in 2050. The five billion litres runs out in 2036.
- For a change in 2035 it costs $1,056 a tonne, up from $613. Electric and hybrid options go from 12.5 to 13.2 Mt for the economy and from 9.9 to 13.0 Mt for owners.
- Renewable diesel in the net zero package costs $259 billion to 2050, up from $149 billion. Emissions on current settings do not change, because buyers choose almost no renewable diesel without a rule.
- The CEFC report's charts were read in a browser. Costs are printed on the bars. Volumes and demand were measured off charts.
- Next: Tom to check the step from plant to site (OD-96), and to choose the diesel price and the battery truck price path.
