# Onsite Transport Decarbonisation Model

Estimates the onsite vehicles, mobile plant and diesel use of Australian industrial sites, how they
decarbonise, and how policy changes that. Connects to SERVO (road freight) and KILN (industrial
energy and grid headroom).

**Status:** diesel at 4,432 named sites, fleets at 92 open-cut mines, deliveries to 2,174 stores, and
a location or area total for every Australian business. Yearly paths to 2050 for 1,033 sites and every
vehicle group, with closures, five technologies and five policies. KILN and SERVO are joined.

- Method: docs/METHOD.md
- Data register: docs/DATA_REGISTER.md
- Decisions: docs/DECISION_LOG.md
- Files to download: docs/DOWNLOADS.md
- Assumptions: config/assumptions.yaml

## Run
```
pip install -e .[dev]
python -m onsite baseline   # Safeguard sites and fleets
python -m onsite economy    # all named sites and national fuel balance
python -m onsite places     # stores, distribution centres and every other business
python -m onsite vehicles   # vehicle counts from site diesel, and road vehicles to 2051
python -m onsite business   # vehicles at every business premises
python -m onsite archetypes # transport moves and the groups they fall into
python -m onsite mines      # whole-site choice at every large open-cut mine, and which facts to find next
python -m onsite paths      # yearly path to 2050 for every vehicle group and site, and the table SERVO and KILN read
python -m onsite macc       # abatement cost of every option at every named site, and a cost curve for each year
python -m onsite dashboard  # tables behind the dashboard page in dashboard/
pytest
```
Data is not stored in this repository. Set `data_root` in config/paths.yaml.

Contains data from OpenStreetMap contributors, under the Open Database Licence.
