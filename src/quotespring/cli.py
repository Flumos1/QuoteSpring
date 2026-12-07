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

from .commodities import wb_pink_sheet_metals, wb_pink_sheet_energy
from .collector import collect_once
from .rpc import RpcClient
from .uniswap import (
    build_candles,
    fetch_recent_swaps,
    get_current_price,
)
from .us_equities import global_quote, daily_series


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


def cmd_collect(args) -> None:
    print("Collecting prices from all pools...")
    records = collect_once()
    for r in records:
        print(json.dumps(r, ensure_ascii=False))
    ok = sum(1 for r in records if "price" in r)
    err = sum(1 for r in records if "error" in r)
    print(f"\nDone: {ok} prices collected, {err} errors. Saved to data/prices.jsonl")


def cmd_metals(args) -> None:
    path = "data/CMO-Historical-Data-Monthly.xlsx"
    records = wb_pink_sheet_metals(path=path, latest_n=args.n)
    # Group by commodity for display
    by_commodity: dict[str, list[dict]] = {}
    for rec in records:
        by_commodity.setdefault(rec["commodity"], []).append(rec)
    print(f"\nWorld Bank Pink Sheet — металлы (последние {args.n} мес., CC BY 4.0)")
    print(f"{'Металл':<18} {'Ед.':<12} {'Дата':<10} {'Цена':>12}")
    print("-" * 56)
    for commodity, rows in sorted(by_commodity.items()):
        latest = rows[-1]
        print(f"{commodity:<18} {latest['unit']:<12} {latest['date']:<10} {latest['price']:>12.2f}")


def cmd_metals_history(args) -> None:
    path = "data/CMO-Historical-Data-Monthly.xlsx"
    records = wb_pink_sheet_metals(path=path, latest_n=args.n)
    for rec in records:
        print(json.dumps(rec, ensure_ascii=False))


def cmd_energy(args) -> None:
    path = "data/CMO-Historical-Data-Monthly.xlsx"
    records = wb_pink_sheet_energy(path=path, latest_n=args.n)
    by_commodity: dict[str, list[dict]] = {}
    for rec in records:
        by_commodity.setdefault(rec["commodity"], []).append(rec)
    print(f"\nWorld Bank Pink Sheet — энергоносители (последние {args.n} мес., CC BY 4.0)")
    print(f"{'Товар':<22} {'Ед.':<12} {'Дата':<10} {'Цена':>12}")
    print("-" * 60)
    for commodity, rows in sorted(by_commodity.items()):
        latest = rows[-1]
        print(f"{commodity:<22} {latest['unit']:<12} {latest['date']:<10} {latest['price']:>12.2f}")


def cmd_us(args) -> None:
    if args.history:
        series = daily_series(args.symbol)
        if series and not series[0].get("error"):
            print(f"История {args.symbol} (100 дней, Alpha Vantage):")
            for rec in series[:args.n]:
                print(json.dumps(rec, ensure_ascii=False))
        else:
            print(f"Ошибка: {series[0] if series else 'нет данных'}")
        return
    q = global_quote(args.symbol)
    if "error" in q:
        print(f"Ошибка: {q}")
        return
    print(json.dumps(q, ensure_ascii=False, indent=2))


def cmd_insider(args) -> None:
    from .equities import sec_insider_transactions, ticker_to_cik
    cik = ticker_to_cik(args.symbol)
    if not cik:
        print(f"Не найден CIK для {args.symbol}")
        return
    recs = sec_insider_transactions(cik, limit=args.n)
    print(f"Инсайдерские сделки {args.symbol} (SEC EDGAR, public domain): {len(recs)}")
    for r in recs:
        print(json.dumps(r, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser(description="QuoteSpring CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("price", help="текущая цена из последнего свопа")
    sp.set_defaults(func=cmd_price)

    sc = sub.add_parser("candles", help="OHLCV свечи из последних блоков")
    sc.add_argument("--blocks", type=int, default=200, help="сколько блоков назад")
    sc.add_argument("--period", type=int, default=300, help="период свечи в секундах")
    sc.set_defaults(func=cmd_candles)

    sm = sub.add_parser("metals", help="последние цены металлов из WB Pink Sheet")
    sm.add_argument("--n", type=int, default=1, help="кол-во последних месяцев на металл")
    sm.set_defaults(func=cmd_metals)

    smh = sub.add_parser("metals-history", help="история цен металлов (JSON lines)")
    smh.add_argument("--n", type=int, default=12, help="кол-во последних месяцев")
    smh.set_defaults(func=cmd_metals_history)

    sco = sub.add_parser("collect", help="collect current prices for all pools -> data/prices.jsonl")
    sco.set_defaults(func=cmd_collect)

    se = sub.add_parser("energy", help="последние цены энергоносителей из WB Pink Sheet")
    se.add_argument("--n", type=int, default=1, help="кол-во последних месяцев")
    se.set_defaults(func=cmd_energy)

    us = sub.add_parser("us", help="котировка акций США (Alpha Vantage, research-only)")
    us.add_argument("symbol", help="тикер, например AAPL")
    us.add_argument("--history", action="store_true", help="показать историю")
    us.add_argument("--n", type=int, default=10, help="кол-во дней истории")
    us.set_defaults(func=cmd_us)

    si = sub.add_parser("insider", help="инсайдерские сделки США (SEC EDGAR, public domain)")
    si.add_argument("symbol", help="тикер, например AAPL")
    si.add_argument("--n", type=int, default=10, help="кол-во Form 4 для разбора")
    si.set_defaults(func=cmd_insider)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
