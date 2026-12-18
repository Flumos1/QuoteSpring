"""QuoteSpring collector — append current prices from all pools to data/prices.jsonl.

Status: RESEARCH_ONLY.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .pools import POOLS
from .rpc import RpcClient
from .uniswap import get_current_price

DATA_DIR = Path("data")
PRICES_FILE = DATA_DIR / "prices.jsonl"


def collect_once() -> list[dict]:
    """Fetch current price for every pool and append results to data/prices.jsonl."""
    client = RpcClient()
    records: list[dict] = []
    for pool in POOLS:
        try:
            q = get_current_price(client, pool)
            if q:
                if not 0.0001 < q.price < 1_000_000:
                    raise ValueError("Decoded quote outside accepted bounds")
                asset = pool.token0 if pool.token0_is_asset else pool.token1
                if asset != pool.label.split("/")[0]:
                    raise ValueError("Incorrect token orientation")
                records.append({
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "event_ts": datetime.fromtimestamp(q.ts, timezone.utc).isoformat(),
                    "block_hash": q.block_hash, "tx": q.tx, "log_index": q.log_index,
                    "sqrt_price_x96": str(q.sqrt_price_x96),
                    "asset": pool.label,
                    "pool": pool.address,
                    "price": round(q.price, 6),
                    "block": q.block,
                    "source": "ethereum_uniswap_v3",
                    "status": "RESEARCH_ONLY",
                })
            else:
                records.append({"ts": datetime.now(timezone.utc).isoformat(), "asset": pool.label, "error": "no recent swap found"})
        except Exception as e:  # noqa: BLE001
            records.append({"ts": datetime.now(timezone.utc).isoformat(), "asset": pool.label, "error": str(e)})
    DATA_DIR.mkdir(exist_ok=True)
    with open(PRICES_FILE, "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records
