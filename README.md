# Onsite Transport Decarbonisation Model

Estimates the onsite vehicles, mobile plant and diesel use of Australian industrial sites, how they
decarbonise, and how policy changes that. Connects to SERVO (road freight) and KILN (industrial
energy and grid headroom).

**Status:** diesel at 4,610 named sites, fleets at 92 open-cut mines, and off-road diesel by SA2 all
run. Networks have a first supermarket estimate. The decision, policy and reconciliation modules are
specified in docs/METHOD.md but not yet built.

- Method: docs/METHOD.md
- Data register: docs/DATA_REGISTER.md
- Decisions: docs/DECISION_LOG.md
- Files to download: docs/DOWNLOADS.md
- Assumptions: config/assumptions.yaml

## Run
```
pip install -e .[dev]
python -m onsite baseline   # Safeguard sites and fleets
python -m onsite economy    # all sites, then every SA2
pytest
```
Data is not stored in this repository. Set `data_root` in config/paths.yaml.
