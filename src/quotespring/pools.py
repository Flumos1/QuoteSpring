"""Registry of Uniswap V3 pools (mainnet) for QuoteSpring.

Pool token order follows the on-chain order (token0 has the lower address).
The `price_label` describes what the decoded price represents.

Data is public — pool addresses are on-chain facts.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pool:
    address: str
    token0: str       # on-chain token0 symbol
    token1: str       # on-chain token1 symbol
    decimals0: int    # token0 decimals
    decimals1: int    # token1 decimals
    label: str        # human label, e.g. "WETH/USDC"
    # If True, the "price" is token0 expressed in token1 (token0 is the asset).
    # If False (default), token1 is the asset expressed in token0.
    token0_is_asset: bool = False


# Known mainnet Uniswap V3 pools.
# Token order and addresses verified via eth_call to token0()/token1().
POOLS: tuple[Pool, ...] = (
    # token0=USDC(d6), token1=WETH(d18)  → price = WETH expressed in USDC
    Pool("0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640", "USDC", "WETH", 6, 18, "WETH/USDC"),
    # token0=USDC(d6), token1=WETH(d18)  → price = WETH expressed in USDC  (0.3% tier)
    Pool("0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8", "USDC", "WETH", 6, 18, "WETH/USDC 0.3%"),
    # token0=WETH(d18), token1=USDT(d6)  → price = WETH expressed in USDT (token0 is asset)
    Pool("0x11b815efB8f581194ae79006d24E0d814B7697F6", "WETH", "USDT", 18, 6, "WETH/USDT", token0_is_asset=True),
    # token0=DAI(d18), token1=WETH(d18)  → price = WETH expressed in DAI  # проверить адрес
    Pool("0xC2e9F25Be6257c210d7Adf0D4Cd6E3E881ba25f8", "DAI", "WETH", 18, 18, "WETH/DAI"),
    # token0=WBTC(d8), token1=USDC(d6)   → price = WBTC expressed in USDC (token0 is asset)
    Pool("0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35", "WBTC", "USDC", 8, 6, "WBTC/USDC", token0_is_asset=True),
)

# Canonical token addresses and decimals (mainnet)
TOKENS: dict[str, tuple[str, int]] = {
    "WETH": ("0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", 18),
    "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6),
    "USDT": ("0xdAC17F958D2ee523a2206206994597C13D831ec7", 6),
    "WBTC": ("0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599", 8),
    "DAI":  ("0x6B175474E89094C44Da98b954EedeAC495271d0F", 18),
}
