"""Build the offline synthetic Nanded geography reference snapshot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.demo_geography import DEFAULT_DEMO_PATH, build_demo_geography


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_DEMO_PATH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace the specified snapshot instead of refusing to overwrite it",
    )
    args = parser.parse_args()
    print(json.dumps(build_demo_geography(args.output, overwrite=args.force), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
