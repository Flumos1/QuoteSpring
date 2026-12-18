"""Offline checks for both stages of the public feed. No live data is modified."""
import hashlib
import json

import pytest

from quotespring.pools import POOLS
from tools import build_public_dataset as build, publish_feed as publish
from tools.feed_contract import APPROVED, validate_records


def quote(**changes):
    row = {"ts": "2026-12-07T15:00:00Z", "asset": POOLS[-1].label, "pool": POOLS[-1].address,
           "block": 26578793, "price": 46694.342207, "source": "ethereum_uniswap_v3",
           "status": "RESEARCH_ONLY"}
    return {**row, **changes}


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    raw = tmp_path / "prices.jsonl"
    raw.write_text(json.dumps(quote()) + "\n", encoding="utf-8")
    output = tmp_path / "public"
    monkeypatch.setattr(build, "PRICES", raw)
    monkeypatch.setattr(build, "OUT", output)
    monkeypatch.setattr(publish, "PUBLIC", output)
    for name, (source, license_name) in APPROVED.items():
        if name == "crypto.jsonl":
            continue
        record = {"source": source, "license": license_name, "attribution": "Тест"}
        monkeypatch.setattr(build, "build_" + name.split(".")[0], lambda row=record: [row])
    return output


def test_byte_hashes_and_provenance(snapshot):
    build.main()
    publish.main()
    manifest = json.loads((snapshot / "manifest.json").read_bytes())
    index = json.loads((snapshot / "api/index.json").read_bytes())
    assert len(manifest["files"]) == len(index["files"]) == 5
    for item, feed in zip(manifest["files"], index["files"], strict=True):
        raw = (snapshot / item["name"]).read_bytes()
        assert b"\r" not in raw and raw.endswith(b"\n")
        assert item["sha256"] == feed["sha256"] == hashlib.sha256(raw).hexdigest()
        assert feed["records"] == item["records"] == 1
        assert feed["bytes"] == len(raw)
    rec = json.loads((snapshot / "crypto.jsonl").read_bytes())
    assert rec["pool"] == POOLS[-1].address and rec["block"] == 26578793


@pytest.mark.parametrize("change", [{"source": "alpha_vantage"}, {"source": None},
                                     {"pool": None}, {"block": None}, {"price": 6.8e20},
                                     {"price": 0.214159}, {"license": "private"}])
def test_bad_raw_price_blocks_build(snapshot, change):
    build.PRICES.write_text("\n".join(map(json.dumps, [quote(), quote(**change)])), encoding="utf-8")
    with pytest.raises(ValueError):
        build.main()
    assert not snapshot.exists()


@pytest.mark.parametrize("name", APPROVED)
def test_source_cannot_cross_groups(name):
    with pytest.raises(ValueError, match="unapproved"):
        validate_records(name, [{"source": "alpha_vantage", "license": APPROVED[name][1]}])


@pytest.mark.parametrize("change", ["crlf", "hash", "source", "conflict", "empty", "extra"])
def test_bad_group_preserves_previous_index(snapshot, change):
    build.main()
    publish.main()
    index = snapshot / "api/index.json"
    previous = index.read_bytes()
    path = snapshot / "crypto.jsonl"
    original = path.read_bytes()
    if change == "crlf":
        path.write_bytes(original.replace(b"\n", b"\r\n"))
    elif change == "hash":
        path.write_bytes(original.replace(b"46694", b"46693"))
    elif change == "source":
        path.write_bytes(original.replace(b"ethereum_uniswap_v3", b"alpha_vantage"))
    elif change == "conflict":
        path.write_bytes(original + original.replace(b"46694", b"46693"))
    elif change == "empty":
        path.write_bytes(b"")
    else:
        (snapshot / "extra.jsonl").write_bytes(original)
    with pytest.raises(ValueError):
        publish.main()
    assert index.read_bytes() == previous
