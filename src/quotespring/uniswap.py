"""QuoteSpring — Uniswap V3 swap reader and OHLCV builder.

Reads Swap events directly from the Ethereum blockchain (public data),
decodes sqrtPriceX96 into a real price, and builds OHLCV candles.

No license, no third-party API: prices come from public on-chain facts.

Status: RESEARCH_ONLY.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .rpc import RpcClient

# Uniswap V3 Swap event signature (keccak256 of the event)
SWAP_TOPIC = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"

# USDC / WETH pool (0.05% fee) — the most liquid ETH/USDC pool on mainnet.
# token0 = USDC (6 decimals), token1 = WETH (18 decimals).
USDC_WETH_POOL = "0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640"

# 2^96 — fixed-point scale for sqrtPriceX96
Q96 = 2 ** 96

# USDC / WETH pool tokens
USDC_ADDRESS = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"  # token0, 6 decimals
WETH_ADDRESS = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"  # token1, 18 decimals


def sqrt_price_x96_to_price(sqrt_price_x96: int, decimals0: int, decimals1: int) -> float:
    """Convert Uniswap sqrtPriceX96 to the human price of token1 in token0.

    raw = (sqrtPriceX96 / 2^96)^2  — token0 units per token1 unit (raw, unscaled)
    human = 10^(decimals1 - decimals0) / raw

    For the USDC/WETH pool (token0=USDC d6, token1=WETH d18):
    human = 10^12 / raw — the price of 1 WETH in USDC.
    """
    raw = (sqrt_price_x96 / Q96) ** 2
    return (10 ** (decimals1 - decimals0)) / raw


def decode_swap(log: dict, decimals0: int = 6, decimals1: int = 18) -> dict | None:
    """Decode a Swap event log into a price observation."""
    data = log.get("data", "")
    if not data or data == "0x":
        return None
    # data is 5 x 32-byte words: amount0, amount1, sqrtPriceX96, liquidity, tick
    body = data[2:]  # strip "0x"
    if len(body) < 64 * 5:
        return None
    amount0 = int(body[0:64], 16)
    # amount1 = body[64:128]
    sqrt_price = int(body[128:192], 16)  # third word = sqrtPriceX96
    if sqrt_price == 0:
        return None
    price = sqrt_price_x96_to_price(sqrt_price, decimals0, decimals1)
    return {
        "tx": log.get("transactionHash"),
        "block": int(log.get("blockNumber", "0x0"), 16),
        "amount0": amount0,  # USDC (6 decimals) — raw
        "price_weth_usdc": price,
    }


@dataclass
class Quote:
    asset: str
    ts: int
    price: float
    block: int
    tx: str
    source: str = "ethereum_uniswap_v3"
    status: str = "RESEARCH_ONLY"


@dataclass
class Candle:
    asset: str
    ts_open: int
    ts_close: int
    open: float
    high: float
    low: float
    close: float
    n_trades: int
    source: str = "ethereum_uniswap_v3"
    status: str = "RESEARCH_ONLY"


def fetch_recent_swaps(client: RpcClient, pool: str = USDC_WETH_POOL, n_blocks: int = 200) -> list[Quote]:
    """Fetch the most recent Swap events for a pool."""
    latest = client.block_number()
    from_block = max(0, latest - n_blocks)
    logs = client.get_logs(from_block, latest, pool, [SWAP_TOPIC])

    quotes: list[Quote] = []
    ts_cache: dict[int, int] = {}
    for log in logs:
        decoded = decode_swap(log)
        if decoded is None:
            continue
        block = decoded["block"]
        if block not in ts_cache:
            block_info = client.get_block(hex(block))
            ts_cache[block] = int(block_info.get("timestamp", "0x0"), 16)
        quotes.append(Quote(
            asset="WETH/USDC",
            ts=ts_cache[block],
            price=decoded["price_weth_usdc"],
            block=block,
            tx=decoded["tx"] or "",
        ))
    quotes.sort(key=lambda q: q.ts)
    return quotes


def build_candles(quotes: list[Quote], period_seconds: int = 300) -> list[Candle]:
    """Aggregate price observations into OHLCV candles."""
    if not quotes:
        return []
    candles: list[Candle] = []
    for q in quotes:
        bucket = q.ts - (q.ts % period_seconds)
        if candles and candles[-1].ts_open == bucket:
            c = candles[-1]
            c.high = max(c.high, q.price)
            c.low = min(c.low, q.price)
            c.close = q.price
            c.n_trades += 1
            c.ts_close = q.ts
        else:
            candles.append(Candle(
                asset=q.asset,
                ts_open=bucket,
                ts_close=q.ts,
                open=q.price,
                high=q.price,
                low=q.price,
                close=q.price,
                n_trades=1,
            ))
    return candles


def get_current_price(client: RpcClient, pool: str = USDC_WETH_POOL) -> Quote | None:
    """Get the latest observed price from the most recent Swap event."""
    latest = client.block_number()
    # look back up to ~1000 blocks to find a recent swap
    for _ in range(10):
        logs = client.get_logs(latest - 200, latest, pool, [SWAP_TOPIC])
        if logs:
            decoded = decode_swap(logs[-1])
            if decoded:
                block_hex = hex(decoded["block"])
                block_info = client.get_block(block_hex)
                ts = int(block_info.get("timestamp", "0x0"), 16)
                return Quote(
                    asset="WETH/USDC",
                    ts=ts,
                    price=decoded["price_weth_usdc"],
                    block=decoded["block"],
                    tx=decoded["tx"] or "",
                )
        latest -= 200
    return None
