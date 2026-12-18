"""Offline regression tests for the two repaired pools and the immutable snapshot."""
from datetime import datetime, timezone
from pathlib import Path
import json
from types import SimpleNamespace

import pytest

from quotespring import collector
from quotespring.pools import POOLS
from quotespring.uniswap import SWAP_TOPIC, get_current_price, latest_swap
from tools import build_public_dataset
from tools.reconcile_archive import build, reprice

PROVIDERS = ("https://eth.drpc.org", "https://ethereum.public.blockpi.network/v1/rpc/public")


def event(pool, block, sqrt, position=1):
    return dict(address=pool.address.lower(), topics=[SWAP_TOPIC], logIndex=hex(position),
                blockNumber=hex(block), blockHash="0x" + "a" * 64,
                transactionHash="0x" + "b" * 64, blockTimestamp=hex(1234), removed=False,
                data="0x" + "0" * 128 + sqrt.rjust(64, "0") + "0" * 128)


@pytest.mark.parametrize("pool,block,sqrt,old,expected", [
    (POOLS[4], 26578793, "159bdf2561ab3fdc65c9c0d0a2", 0.214159, 46694.342207),
    (POOLS[2], 26578800, "02803b8df910f28e35d642", 6.866954595778325e20, 1456.249617),
])
def test_reprice(pool, block, sqrt, old, expected):
    log = event(pool, block, sqrt)
    raw = dict(ts="2026-12-07T14:00:52Z", price=old, source="ethereum_uniswap_v3",
               pool=pool.address, block=block, asset=pool.label)
    sources = {source: [log.copy()] for source in PROVIDERS}
    evidence = {(pool.address.lower(), block): sources}
    rows, changes, repeats, _ = reprice([raw, {**raw, "price": expected}], evidence)
    assert len(rows) == len(changes) == 1 and repeats == [2]
    assert changes[0]["corrected"] == rows[0]["price"] == expected
    assert rows[0]["pit_usable"] is False and rows[0]["event_ts"] == rows[0]["ts"]
    assert rows[0]["collection_started_at"] == raw["ts"]
    sources[PROVIDERS[0]][0]["data"] = "0x00"
    with pytest.raises(ValueError, match="disagree"):
        reprice([raw], evidence)
    sources.pop(PROVIDERS[0])
    with pytest.raises(ValueError, match="independent"):
        reprice([raw], evidence)


def test_last_swap_and_reorg():
    pool = POOLS[4]
    last = event(pool, 100, "159bdf2561ab3fdc65c9c0d0a2", 7)
    logs = [{**last, "logIndex": "0xf", "removed": True}, last, {**last, "logIndex": "0x6"}]
    assert latest_swap(logs, pool) is last
    client = SimpleNamespace(block_number=lambda: 100, get_logs=lambda *a: logs,
                             get_block=lambda h: {"hash": last["blockHash"], "timestamp": hex(1234)})
    quote = get_current_price(client, pool)
    assert quote.log_index == 7 and quote.block_hash == last["blockHash"]
    client.get_block = lambda h: {"hash": "other"}
    with pytest.raises(ValueError, match="Block changed"):
        get_current_price(client, pool)


def test_collector_provenance(tmp_path, monkeypatch):
    pool = POOLS[2]
    row = event(pool, 100, "02803b8df910f28e35d642")
    client = SimpleNamespace(block_number=lambda: 100, get_logs=lambda *a: [row],
                             get_block=lambda h: {"hash": row["blockHash"], "timestamp": hex(1234)})
    monkeypatch.setattr(collector, "RpcClient", lambda: client)
    monkeypatch.setattr(collector, "POOLS", [pool])
    monkeypatch.setattr(collector, "DATA_DIR", tmp_path)
    monkeypatch.setattr(collector, "PRICES_FILE", tmp_path / "prices.jsonl")
    quote, = collector.collect_once()
    assert quote["price"] == 1456.249617
    assert quote["tx"] == row["transactionHash"] and quote["log_index"] == 1
    assert datetime.fromisoformat(quote["ts"]) > datetime.fromisoformat(quote["event_ts"])
    monkeypatch.setattr(build_public_dataset, "PRICES", collector.PRICES_FILE)
    assert build_public_dataset.build_crypto()[0]["sqrt_price_x96"] == quote["sqrt_price_x96"]


def test_no_overwrite(tmp_path):
    with pytest.raises(FileExistsError):
        build(None, None, None, tmp_path)
