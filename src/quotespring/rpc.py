"""QuoteSpring — RPC client with failover over public endpoints.

Status: RESEARCH_ONLY.
Reads public blockchains via free community RPC endpoints (no license).
"""
from __future__ import annotations

import time
from typing import Any

import requests

# Free public RPC endpoints (community, no license required to read public chain data)
DEFAULT_ENDPOINTS: tuple[str, ...] = (
    "https://ethereum.publicnode.com",
    "https://cloudflare-eth.com",
    "https://rpc.ankr.com/eth",
)

TIMEOUT = 30
MAX_RETRIES = 2


class RpcError(RuntimeError):
    pass


class RpcClient:
    """JSON-RPC client with failover across public endpoints."""

    def __init__(self, endpoints: tuple[str, ...] = DEFAULT_ENDPOINTS):
        self.endpoints = list(endpoints)
        self._idx = 0

    def _call(self, endpoint: str, method: str, params: list[Any]) -> Any:
        payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
        resp = requests.post(endpoint, json=payload, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise RpcError(f"{method} failed: {data['error']}")
        return data.get("result")

    def call(self, method: str, params: list[Any]) -> Any:
        """Call with failover across endpoints."""
        last_err: Exception | None = None
        for attempt in range(MAX_RETRIES + 1):
            for i in range(len(self.endpoints)):
                endpoint = self.endpoints[(self._idx + i) % len(self.endpoints)]
                try:
                    return self._call(endpoint, method, params)
                except Exception as e:  # noqa: BLE001
                    last_err = e
            time.sleep(1.0 * (attempt + 1))
        raise RpcError(f"All endpoints failed for {method}: {last_err}")

    def block_number(self) -> int:
        return int(self.call("eth_blockNumber", []), 16)

    def get_block(self, number: int | str) -> dict:
        hex_n = hex(number) if isinstance(number, int) else number
        return self.call("eth_getBlockByNumber", [hex_n, False])

    def get_logs(self, from_block: int, to_block: int, address: str, topics: list[str]) -> list[dict]:
        return self.call(
            "eth_getLogs",
            [{
                "fromBlock": hex(from_block),
                "toBlock": hex(to_block),
                "address": address,
                "topics": topics,
            }],
        )
