"""QuoteSpring - Uniswap V3 swap reader and OHLCV builder.

Reads Swap events directly from the Ethereum blockchain (public data),
decodes sqrtPriceX96 into a real price, and builds OHLCV candles.

No license, no third-party API: prices come from public on-chain facts.

Status: RESEARCH_ONLY.
"""
from __future__ import annotations

from dataclasses import dataclass

from .pools import Pool, POOLS
from .rpc import RpcClient

# Uniswap V3 Swap event signature (keccak256 of the event)
SWAP_TOPIC = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"

# 2^96 - fixed-point scale for sqrtPriceX96
Q96 = 2 ** 96

# Default pool kept for backward compatibility
_DEFAULT_POOL = POOLS[0]  # WETH/USDC 0.05%


def sqrt_price_x96_to_price(
    sqrt_price_x96: int,
    decimals0: int,
    decimals1: int,
    token0_is_asset: bool = False,
) -> float:
    """Convert Uniswap sqrtPriceX96 to a human asset price.

    raw = (sqrtPriceX96 / 2^96)^2  = token0_units / token1_unit  (unscaled).

    When token1 is the asset (token0 is the quote stablecoin):
        price = 10^(d1 - d0) / raw      (e.g. USDC/WETH pool -> WETH price in USDC)

    When token0 is the asset (token1 is the quote stablecoin, token0_is_asset=True):
        price = raw * 10^(d0 - d1)      (e.g. WETH/USDT pool -> WETH price in USDT)
    """
    raw = (sqrt_price_x96 / Q96) ** 2
    if token0_is_asset:
        return raw * (10 ** (decimals0 - decimals1))
    return (10 ** (decimals1 - decimals0)) / raw


def decode_swap(log: dict, pool: Pool) -> dict | None:
    """Decode a Swap event log into a price observation for the given pool."""
    data = log.get("data", "")
    if not data or data == "0x":
        return None
    # data: 5 x 32-byte words: amount0, amount1, sqrtPriceX96, liquidity, tick
    body = data[2:]  # strip "0x"
    if len(body) < 64 * 5:
        return None
    sqrt_price = int(body[128:192], 16)  # third word = sqrtPriceX96
    if sqrt_price == 0:
        return None
    price = sqrt_price_x96_to_price(
        sqrt_price, pool.decimals0, pool.decimals1, pool.token0_is_asset
    )
    return {
        "tx": log.get("transactionHash"),
        "block": int(log.get("blockNumber", "0x0"), 16),
        "price": price,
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


def fetch_recent_swaps(
    client: RpcClient,
    pool: Pool = _DEFAULT_POOL,
    n_blocks: int = 200,
) -> list[Quote]:
    """Fetch the most recent Swap events for a pool."""
    latest = client.block_number()
    from_block = max(0, latest - n_blocks)
    logs = client.get_logs(from_block, latest, pool.address, [SWAP_TOPIC])

    quotes: list[Quote] = []
    ts_cache: dict[int, int] = {}
    for log in logs:
        decoded = decode_swap(log, pool)
        if decoded is None:
            continue
        block = decoded["block"]
        if block not in ts_cache:
            block_info = client.get_block(hex(block))
            ts_cache[block] = int(block_info.get("timestamp", "0x0"), 16)
        quotes.append(Quote(
            asset=pool.label,
            ts=ts_cache[block],
            price=decoded["price"],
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


def get_current_price(
    client: RpcClient,
    pool: Pool = _DEFAULT_POOL,
) -> Quote | None:
    """Get the latest observed price from the most recent Swap event for a pool."""
    latest = client.block_number()
    for _ in range(10):
        logs = client.get_logs(latest - 200, latest, pool.address, [SWAP_TOPIC])
        if logs:
            decoded = decode_swap(logs[-1], pool)
            if decoded:
                block_hex = hex(decoded["block"])
                block_info = client.get_block(block_hex)
                ts = int(block_info.get("timestamp", "0x0"), 16)
                return Quote(
                    asset=pool.label,
                    ts=ts,
                    price=decoded["price"],
                    block=decoded["block"],
                    tx=decoded["tx"] or "",
                )
        latest -= 200
    return None
