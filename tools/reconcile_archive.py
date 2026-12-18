"""Reproduce the local 17 December revision from recorded, independent RPC evidence.

Run from the QuoteSpring root as python -m tools.reconcile_archive --help.
The destination must be new. Existing snapshots and the raw collector are immutable.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from quotespring.pools import POOLS
from quotespring.uniswap import decode_swap, latest_swap
from .feed_contract import APPROVED, encode_records, inspect_snapshot, validate_records
from .publish_feed import NOTE, SOURCES

POOLS_BY_ID = {p.address.lower(): p for p in POOLS}
ARCHIVES = {"https://eth.drpc.org", "https://ethereum.public.blockpi.network/v1/rpc/public",
            "https://rpc.mevblocker.io"}
IDENTITY = ("address", "blockNumber", "blockHash", "transactionHash", "logIndex",
            "data", "blockTimestamp")


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
            + "\n").encode("utf-8")


def digest(raw):
    return sha256(raw).hexdigest()


def read_evidence(directory):
    groups = defaultdict(lambda: defaultdict(list))
    receipts, times = {}, []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_bytes())
        provider = data["source"]
        if provider not in ARCHIVES or data["query"]["method"] != "eth_getLogs":
            raise ValueError("Unexpected RPC evidence")
        receipts[path.name] = encode(data)
        times.append(data["retrieved_at"])
        for event in data["selected_logs"]:
            key = event["address"].lower(), int(event["blockNumber"], 16)
            groups[key][provider].append(event)
    if not times:
        raise ValueError("Missing RPC evidence")
    return groups, receipts, max(times)


def reprice(raw, evidence):
    observations, changes, repeated, early = {}, [], [], []
    for index, row in enumerate(raw, start=1):
        key = row["pool"].lower(), row["block"]
        pool = POOLS_BY_ID[key[0]]
        if (row["asset"] != pool.label or row["source"] != APPROVED["crypto.jsonl"][0]
                or row.get("status", "RESEARCH_ONLY") != "RESEARCH_ONLY"
                or row.get("license", APPROVED["crypto.jsonl"][1]) != APPROVED["crypto.jsonl"][1]):
            raise ValueError(f"Unexpected source or pool in row {index}")
        sources = evidence.get(key, {})
        if len(sources) < 2:
            raise ValueError(f"Missing independent confirmation {key}")
        events = [latest_swap(logs, pool) for logs in sources.values()]
        if None in events or len({tuple(e[k] for k in IDENTITY) for e in events}) != 1:
            raise ValueError(f"Archives disagree {key}")
        event = events[0]
        decoded = decode_swap(event, pool)
        if not decoded or decoded["block"] != key[1] or event["address"].lower() != key[0]:
            raise ValueError(f"Unexpected event {key}")
        event_time = datetime.fromtimestamp(int(event["blockTimestamp"], 16), timezone.utc)
        observed = datetime.fromisoformat(row["ts"])
        if observed < event_time:
            early.append(index)  # Old collector stamped the start of the entire five-pool run.
        value = round(decoded["price"], 6)
        if row["price"] != value:
            changes.append({"input_line": index, "asset": pool.label, "block": key[1],
                            "observed_before_revision": row["price"], "corrected": value,
                            "tx": decoded["tx"], "log_index": int(event["logIndex"], 16),
                            "archives": sorted(sources)})
        if key in observations:
            if observed < datetime.fromisoformat(observations[key]["collection_started_at"]):
                raise ValueError("Input must be ordered by collection time")
            repeated.append(index)
            continue
        observations[key] = {"ts": event_time.isoformat(), "ts_basis": "block_time",
                             "collection_started_at": row["ts"], "pit_usable": False,
                             "asset": pool.label, "price": value,
                             "pool": pool.address, "block": key[1], "block_hash": event["blockHash"],
                             "tx": decoded["tx"], "log_index": int(event["logIndex"], 16),
                             "event_ts": event_time.isoformat(),
                             "sqrt_price_x96": str(int(event["data"][130:194], 16)),
                             "source": row["source"], "license": APPROVED["crypto.jsonl"][1],
                             "status": "RESEARCH_ONLY"}
    if set(observations) != set(evidence):
        raise ValueError("Raw and archived pool/block sets differ")
    quotes = list(observations.values())
    validate_records("crypto.jsonl", quotes)
    return quotes, changes, repeated, early


def build(raw, legacy, evidence_dir, destination):
    if destination.exists():
        raise FileExistsError(destination)
    groups, evidence, checked_at = read_evidence(evidence_dir)
    original = [json.loads(line) for line in raw.read_bytes().splitlines()]
    quotes, changes, repeated, early = reprice(original, groups)
    output = {"crypto.jsonl": quotes}
    legacy_manifest = json.loads((legacy / "manifest.json").read_bytes())
    inputs = {}
    for entry in legacy_manifest["files"]:
        name = entry["name"]
        if name not in APPROVED or name in inputs:
            raise ValueError("Unknown or duplicate legacy group")
        payload = (legacy / name).read_bytes().replace(b"\r\n", b"\n")
        rows = [json.loads(line) for line in payload.splitlines()]
        if digest(payload) != entry["sha256"] or len(rows) != entry["records"]:
            raise ValueError(f"Unexpected legacy data: {name}")
        inputs[name] = entry["sha256"]
        if name == "crypto.jsonl":
            continue
        if name == "metals.jsonl":
            for row in rows:
                row.setdefault("source", APPROVED[name][0])
                row.setdefault("license", APPROVED[name][1])
                row.setdefault("attribution", "World Bank, Commodity Markets Outlook, Pink Sheet, "
                               "https://www.worldbank.org/en/research/commodity-markets")
        validate_records(name, rows)
        output[name] = rows
    if set(output) != set(APPROVED) or set(inputs) != set(APPROVED):
        raise ValueError("Missing group")
    payloads = {name: encode_records(output[name]) for name in APPROVED}
    metadata = {"files": [{"name": name, "records": len(output[name]), "sha256": digest(data)}
                          for name, data in payloads.items()],
                "schema": "quotespring.data_manifest.v1", "status": "RESEARCH_ONLY", "admission": False}
    audit = {"schema": "quotespring.reconciliation.v1", "status": "RESEARCH_ONLY", "admission": False,
             "checked_at": checked_at, "collector_rows": len(original),
             "collector_sha256_lf": digest(raw.read_bytes().replace(b"\r\n", b"\n")),
             "base_sha256_lf": inputs, "changes": changes, "repeated_lines": repeated,
             "unique_quotes": len(quotes), "min_archives_per_event": min(map(len, groups.values())),
             "selection": "Final canonical Swap by log index per pool and block. ts is block time.",
             "started_before_event": early, "pit_usable": False,
             "time_note": "Only batch start was recorded, so historical data availability is unknown.",
             "scope": "Only crypto events revalidated. The four other groups retain their historical dates.",
             "evidence_sha256": {k: digest(v) for k, v in evidence.items()},
             "manifest_sha256": digest(encode(metadata))}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        stage = Path(scratch) / "release"
        path = stage / "data"
        (path / "api").mkdir(parents=True)
        (stage / "evidence").mkdir()
        for name, data in payloads.items():
            (path / name).write_bytes(data)
        for name, data in evidence.items():
            (stage / "evidence" / name).write_bytes(data)
        (path / "manifest.json").write_bytes(encode(metadata))
        files = inspect_snapshot(path)
        for item in files:
            source = SOURCES[item["name"]]
            item.update(source=source["name"], license=source["license"])
        feed = {"schema": "quotespring.feed.v1", "updated_at": checked_at, "status": "RESEARCH_ONLY",
                "admission": False, "license": "CC0-1.0", "files": files, "note": NOTE}
        (path / "api/index.json").write_bytes(encode(feed))
        audit["api_sha256"] = digest(encode(feed))
        (stage / "audit.json").write_bytes(encode(audit))
        shutil.copytree(stage, destination, copy_function=shutil.copyfile)
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/prices.jsonl"))
    parser.add_argument("--legacy", type=Path, default=Path("../QuoteSpring-Data-public/data"))
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    audit = build(args.raw, args.legacy, args.evidence, args.out)
    print(f"{audit['collector_rows']} observations, {len(audit['changes'])} corrections, "
          f"{len(audit['repeated_lines'])} repeats, {audit['unique_quotes']} unique quotes")


if __name__ == "__main__":
    main()
