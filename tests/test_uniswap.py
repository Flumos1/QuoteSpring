"""Tests for QuoteSpring core: price decoding and OHLCV building.

Run without network — pure math on known values.
"""
import pytest

from quotespring.pools import Pool
from quotespring.uniswap import (
    Q96,
    build_candles,
    decode_swap,
    sqrt_price_x96_to_price,
)
from quotespring.uniswap import Quote

# USDC/WETH pool: token0=USDC(d6), token1=WETH(d18), token1 is asset
USDC_WETH = Pool("0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640", "USDC", "WETH", 6, 18, "WETH/USDC")


def test_price_decoding_known_value():
    """For ETH = $3600, price = 10^(18-6)/raw = 10^12/raw, raw = 10^12/3600."""
    raw = 10 ** 12 / 3600
    sqrt_price = int(raw ** 0.5 * Q96)
    price = sqrt_price_x96_to_price(sqrt_price, decimals0=6, decimals1=18)
    assert abs(price - 3600) < 5, f"expected ~3600, got {price}"


def test_price_decoding_inverse():
    """Round-trip: a known price maps back correctly."""
    for expected in (100, 1000, 5000, 20000):
        raw = 10 ** 12 / expected
        sqrt_price = int(raw ** 0.5 * Q96)
        price = sqrt_price_x96_to_price(sqrt_price, 6, 18)
        assert abs(price - expected) / expected < 0.02, f"{expected} -> {price}"


def test_price_decoding_token0_is_asset():
    """When token0 is the asset (e.g. WBTC/USDC), price = raw * 10^(d0-d1)."""
    # WBTC = $50000: raw = price * 10^(d1-d0) = 50000 * 10^(6-8) = 500
    raw = 50000 * (10 ** (6 - 8))
    sqrt_price = int(raw ** 0.5 * Q96)
    price = sqrt_price_x96_to_price(sqrt_price, decimals0=8, decimals1=6, token0_is_asset=True)
    assert abs(price - 50000) / 50000 < 0.02, f"expected ~50000, got {price}"


def test_decode_swap():
    """Decode a synthetic Swap log for the USDC/WETH pool."""
    raw = 10 ** 12 / 1500  # ETH = $1500
    sqrt_price = int(raw ** 0.5 * Q96)
    # 5 x 32-byte words: amount0, amount1, sqrtPriceX96, liquidity, tick
    word0 = f"{1500000:064x}"  # amount0 = 1.5 USDC
    word1 = f"{(2 ** 256 - 10 ** 18):064x}"  # amount1 negative
    word2 = f"{sqrt_price:064x}"
    word3 = f"{123456:064x}"  # liquidity
    word4 = f"{199000:064x}"  # tick
    data = "0x" + word0 + word1 + word2 + word3 + word4
    log = {"data": data, "transactionHash": "0xabc", "blockNumber": hex(100)}
    decoded = decode_swap(log, USDC_WETH)
    assert decoded is not None
    assert abs(decoded["price"] - 1500) < 30
    assert decoded["block"] == 100


def test_decode_swap_empty():
    assert decode_swap({"data": "0x"}, USDC_WETH) is None
    assert decode_swap({"data": ""}, USDC_WETH) is None


def test_build_candles():
    """OHLCV aggregation over a fixed period."""
    quotes = [
        Quote(asset="WETH/USDC", ts=1000, price=1500.0, block=1, tx="0x1"),
        Quote(asset="WETH/USDC", ts=1010, price=1510.0, block=2, tx="0x2"),
        Quote(asset="WETH/USDC", ts=1020, price=1490.0, block=3, tx="0x3"),
        Quote(asset="WETH/USDC", ts=1300, price=1600.0, block=4, tx="0x4"),
    ]
    candles = build_candles(quotes, period_seconds=300)
    assert len(candles) == 2
    c0 = candles[0]
    assert c0.open == 1500.0
    assert c0.high == 1510.0
    assert c0.low == 1490.0
    assert c0.close == 1490.0
    assert c0.n_trades == 3
    c1 = candles[1]
    assert c1.open == c1.close == 1600.0
    assert c1.n_trades == 1


def test_build_candles_empty():
    assert build_candles([]) == []
