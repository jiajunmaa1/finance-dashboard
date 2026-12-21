"""CLI entry point: `python -m pipeline [--out site/data] [--strict] [--seed-url URL]`."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .build import run

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines) so local runs can keep FRED_API_KEY out of the shell."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh macro dashboard data")
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "data", help="output directory")
    parser.add_argument("--strict", action="store_true", help="exit 1 if any series is stale or failed")
    parser.add_argument("--seed-url", default=os.environ.get("SEED_URL"),
                        help="deployed site URL to seed previous data from when no local copy exists")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    print(f"Refreshing data -> {args.out}")
    return run(args.out, seed_url=args.seed_url, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
