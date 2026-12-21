"""python -m onsite baseline [--data-root PATH]"""
import argparse
from pathlib import Path

import pandas as pd
import yaml

from onsite.fleet import estimate
from onsite.ingest.safeguard import load
from onsite.sites.baseline import build

ROOT = Path(__file__).resolve().parents[2]


def assumptions() -> dict:
    items = yaml.safe_load((ROOT / "config/assumptions.yaml").read_text(encoding="utf-8"))
    return {i["name"]: i["value"] for i in items}


def main() -> None:
    p = argparse.ArgumentParser(prog="onsite")
    p.add_argument("command", choices=["baseline"])
    p.add_argument("--data-root")
    args = p.parse_args()
    paths = yaml.safe_load((ROOT / "config/paths.yaml").read_text(encoding="utf-8"))
    ug = set(yaml.safe_load((ROOT / "config/underground.yaml").read_text(encoding="utf-8")))
    root = Path(args.data_root or paths["data_root"])
    sites = load(root / paths["raw"]["safeguard_facilities"])
    missing = ug - set(sites.facility)
    if missing:
        raise ValueError(f"underground.yaml names not in the facility table: {missing}")
    a = assumptions()
    out = build(sites, a, ug)
    dest = root / paths["processed_dir"] / "site_baseline_2024-25.csv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.round(3).to_csv(dest, index=False)
    print(f"{len(out)} facilities written to {dest}")

    ev = pd.read_csv(root / paths["evidence"]["fleet"])
    unknown = set(ev.facility) - set(out.facility)
    if unknown:
        raise ValueError(f"evidence names not in the facility table: {unknown}")
    fleet, cal = estimate.build(out, ev, a)
    fleet.to_csv(dest.with_name("site_fleet_2024-25.csv"), index=False)
    cal["sites"][["facility", "count", "ml", "ml_per_truck", "loo_count", "loo_error"]].round(3) \
        .to_csv(dest.with_name("fleet_calibration.csv"), index=False)
    print(f"ML per haul truck: {cal['low']:.2f} / {cal['central']:.2f} / {cal['high']:.2f}")


if __name__ == "__main__":
    main()
