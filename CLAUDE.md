# Onsite transport model: context for coding sessions

Read docs/METHOD.md first. Owner: Tom Wood (Rennie Advisory).

- Docs are mirrored in the claude.ai Project "Onsite Transport Decarbonisation Module".
- Data lives in OneDrive (config/paths.yaml), never in git.
- Every assumption goes in config/assumptions.yaml with an OT- ID. Code never hard-codes them.
- Python 3.11+. Zones are ASGS 2021 SA2, matching SERVO and Recon. Annual steps to 2050.
- Every vehicle count stores evidence level, source, date, and low, central and high values.
- Models connect only through the shared site ledger (METHOD section 7).
- Hydrogen is in scope here, unlike SERVO.
- Australian English. No em dashes.

Module map: ingest | sites | energy | fleet | technology | decision | policy | reconcile | outputs
