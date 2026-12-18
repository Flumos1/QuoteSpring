"""Publish the Open Quotes Feed API manifest (CC0).

Reads the JSONL files produced by build_public_dataset.py from data/public/,
then writes data/public/api/index.json with schema quotespring.feed.v1.

Usage:
    python tools/publish_feed.py

If data/public/*.jsonl are missing, run build_public_dataset.py first.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .feed_contract import inspect_snapshot
else:
    from feed_contract import inspect_snapshot

PUBLIC = Path("data/public")

NOTE = (
    "Open Quotes Feed — CC0 compilation, source terms still apply. Market facts "
    "from public blockchains and open government sources. "
    "FX: Federal Reserve H.10 (public domain, Board of Governors of the "
    "Federal Reserve System). "
    "Bonds: US Treasury Daily Par Yield Curve (public domain, "
    "U.S. Department of the Treasury). "
    "Metals: World Bank, Commodity Markets Outlook, Pink Sheet (CC BY 4.0). "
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


def main() -> None:
    files_meta = inspect_snapshot(PUBLIC)
    total_records = sum(entry["records"] for entry in files_meta)
    for entry in files_meta:
        source = SOURCES[entry["name"]]
        entry.update(source=source["name"], license=source["license"])
    feed = {
        "schema": "quotespring.feed.v1",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license": "CC0-1.0",
        "files": files_meta,
        "note": NOTE,
    }

    index = PUBLIC / "api/index.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8", newline="\n")
    print(index)
    print(f"Files: {len(files_meta)}, total records: {total_records}, license: CC0-1.0")


if __name__ == "__main__":
    main()
