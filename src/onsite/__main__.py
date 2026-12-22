"""python -m onsite {baseline|economy|places|vehicles|business|archetypes|pilots|mines|paths|dashboard} [--data-root PATH]"""
import argparse
from pathlib import Path

from onsite import pipeline


def main() -> None:
    p = argparse.ArgumentParser(prog="onsite")
    p.add_argument("command", choices=["baseline", "economy", "places", "vehicles",
                                       "business", "archetypes", "pilots", "mines", "paths",
                                       "dashboard"])
    p.add_argument("--data-root")
    args = p.parse_args()
    root = Path(args.data_root or pipeline.config("paths")["data_root"])
    getattr(pipeline, args.command)(root)


if __name__ == "__main__":
    main()
