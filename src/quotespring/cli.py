"""QuoteSpring CLI — fetch live quotes from the public blockchain.

Example:
    python -m quotespring.cli price
    python -m quotespring.cli candles --blocks 200 --period 300

Status: RESEARCH_ONLY. Public data, no license.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from .rpc import RpcClient
from .uniswap import (
    build_candles,
    fetch_recent_swaps,
    get_current_price,
)


def _ts_to_iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def cmd_price(args) -> None:
    client = RpcClient()
    print(f"RPC: {client.endpoints[0]} (block {client.block_number()})")
    quote = get_current_price(client)
    if quote is None:
        print("Нет свежих свопов в последних блоках.")
        sys.exit(1)
    print(json.dumps({
        "asset": quote.asset,
        "price_usd": round(quote.price, 2),
        "ts": _ts_to_iso(quote.ts),
        "block": quote.block,
        "tx": quote.tx,
        "source": quote.source,
        "status": quote.status,
    }, ensure_ascii=False, indent=2))


def cmd_candles(args) -> None:
    client = RpcClient()
    print(f"RPC: {client.endpoints[0]} (block {client.block_number()})")
    quotes = fetch_recent_swaps(client, n_blocks=args.blocks)
    print(f"Свопов: {len(quotes)}")
    candles = build_candles(quotes, period_seconds=args.period)
    for c in candles:
        print(json.dumps({
            "ts_open": _ts_to_iso(c.ts_open),
            "open": round(c.open, 2),
            "high": round(c.high, 2),
            "low": round(c.low, 2),
            "close": round(c.close, 2),
            "n_trades": c.n_trades,
        }, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser(description="QuoteSpring CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("price", help="текущая цена из последнего свопа")
    sp.set_defaults(func=cmd_price)

    sc = sub.add_parser("candles", help="OHLCV свечи из последних блоков")
    sc.add_argument("--blocks", type=int, default=200, help="сколько блоков назад")
    sc.add_argument("--period", type=int, default=300, help="период свечи в секундах")
    sc.set_defaults(func=cmd_candles)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
