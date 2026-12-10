"""Publish the Open Quotes Feed API manifest (CC0).

Reads the JSONL files produced by build_public_dataset.py from data/public/,
then writes data/public/api/index.json with schema quotespring.feed.v1.

Usage:
    python tools/publish_feed.py

If data/public/*.jsonl are missing, run build_public_dataset.py first.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PUBLIC = Path("data/public")
API_DIR = PUBLIC / "api"
INDEX = API_DIR / "index.json"

JSONL_FILES = [
    "crypto.jsonl",
    "us_insiders.jsonl",
    "metals.jsonl",
    "fx.jsonl",
    "bonds.jsonl",
]

NOTE = (
    "Open Quotes Feed — public-domain compilation of market facts "
    "from public blockchains and open government sources. "
    "FX: Federal Reserve H.10 (public domain, Board of Governors of the "
    "Federal Reserve System). "
    "Bonds: US Treasury Daily Par Yield Curve (public domain, "
    "U.S. Department of the Treasury). "
    "Consume via git raw URL or local clone. "
    "Free public RPC endpoints are used; rate limits apply."
)

SOURCES = {
    "crypto.jsonl":      {"name": "Ethereum Uniswap V3",                  "license": "public blockchain data"},
    "us_insiders.jsonl": {"name": "SEC EDGAR Form 4",                     "license": "public domain (US government work)"},
    "metals.jsonl":      {"name": "World Bank Pink Sheet",                 "license": "CC BY 4.0"},
    "fx.jsonl":          {"name": "Federal Reserve H.10",                  "license": "public domain (US government work)"},
    "bonds.jsonl":       {"name": "US Treasury Daily Par Yield Curve",     "license": "public domain (US government work)"},
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def count_records(path: Path) -> int:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return 0
    return sum(1 for line in text.splitlines() if line.strip())


def main() -> None:
    missing = [f for f in JSONL_FILES if not (PUBLIC / f).exists()]
    if missing:
        print(
            f"ERROR: missing files in {PUBLIC}: {missing}\n"
            "Run:  python tools/build_public_dataset.py",
            file=sys.stderr,
        )
        sys.exit(1)

    API_DIR.mkdir(parents=True, exist_ok=True)

    files_meta = []
    total_records = 0
    for name in JSONL_FILES:
        path = PUBLIC / name
        records = count_records(path)
        total_records += records
        files_meta.append(
            {
                "name": name,
                "records": records,
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
                "source": SOURCES[name]["name"],
                "license": SOURCES[name]["license"],
            }
        )

    feed = {
        "schema": "quotespring.feed.v1",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license": "CC0-1.0",
        "files": files_meta,
        "note": NOTE,
    }

    INDEX.write_text(json.dumps(feed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(INDEX)
    print(f"Files: {len(files_meta)}, total records: {total_records}, license: CC0-1.0")


if __name__ == "__main__":
    main()
