"""Registry of Uniswap V3 pools (mainnet) for QuoteSpring.

Each pool: (address, token0_symbol, token1_symbol, decimals0, decimals1).
Data is public — pool addresses are on-chain facts.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pool:
    address: str
    token0: str
    token1: str
    decimals0: int
    decimals1: int
    label: str  # e.g. "WETH/USDC"


# Known mainnet Uniswap V3 pools (most liquid).
# token0/token1 follow the on-chain order (lower address first).
POOLS: tuple[Pool, ...] = (
    # WETH/USDC 0.05%  — token0=USDC(d6), token1=WETH(d18)
    Pool("0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640", "USDC", "WETH", 6, 18, "WETH/USDC"),
    # WETH/USDC 0.3%   — token0=USDC(d6), token1=WETH(d18)
    Pool("0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8", "USDC", "WETH", 6, 18, "WETH/USDC 0.3%"),
    # WETH/USDT 0.05%  — token0=USDT(d6), token1=WETH(d18)
    Pool("0x11b815efB8f581194ae79006d24E0d814B7697F6", "USDT", "WETH", 6, 18, "WETH/USDT"),
    # WETH/DAI 0.3%    — token0=DAI(d18), token1=WETH(d18)  # проверить адрес
    Pool("0xC2e9F25Be6257c210d7Adf0D4Cd6E3E881ba25f8", "DAI", "WETH", 18, 18, "WETH/DAI"),
    # WBTC/USDC 0.3%   — token0=USDC(d6), token1=WBTC(d8)   # проверить адрес
    Pool("0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35", "USDC", "WBTC", 6, 8, "WBTC/USDC"),
)

# Canonical token addresses and decimals (mainnet)
TOKENS: dict[str, tuple[str, int]] = {
    "WETH": ("0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", 18),
    "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6),
    "USDT": ("0xdAC17F958D2ee523a2206206994597C13D831ec7", 6),
    "WBTC": ("0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599", 8),
    "DAI":  ("0x6B175474E89094C44Da98b954EedeAC495271d0F", 18),
}
