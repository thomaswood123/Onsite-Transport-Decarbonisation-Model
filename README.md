# Onsite Transport Decarbonisation Model

Estimates the onsite vehicles, mobile plant and diesel use of Australian industrial sites, how they
decarbonise, and how policy changes that. Connects to SERVO (road freight) and KILN (industrial
energy and grid headroom).

**Status:** the diesel baseline and first fleet estimate run. The decision, policy and reconciliation
modules are specified in docs/METHOD.md but not yet built.

- Method: docs/METHOD.md
- Data register: docs/DATA_REGISTER.md
- Decisions: docs/DECISION_LOG.md
- Files to download: docs/DOWNLOADS.md
- Assumptions: config/assumptions.yaml

## Run
```
pip install -e .[dev]
python -m onsite baseline
pytest
```
Data is not stored in this repository. Set `data_root` in config/paths.yaml.
