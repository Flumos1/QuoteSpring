"""Shared checks for newly built QuoteSpring snapshots. No network access."""
from datetime import datetime
import hashlib
import json
import math

from quotespring.pools import POOLS

PUBLIC_DOMAIN = "public domain (US government work)"
APPROVED = {
    "crypto.jsonl": ("ethereum_uniswap_v3", "public blockchain data"),
    "us_insiders.jsonl": ("sec_edgar_form4", PUBLIC_DOMAIN),
    "metals.jsonl": ("worldbank_pinksheet", "CC BY 4.0"),
    "fx.jsonl": ("fed_h10", PUBLIC_DOMAIN),
    "bonds.jsonl": ("us_treasury_yield_curve", PUBLIC_DOMAIN),
}
POOL_NAMES = {pool.address.lower(): pool.label for pool in POOLS}


def validate_records(name, rows):
    """Reject empty groups, mismatched sources and ambiguous snapshots."""
    expected = APPROVED[name]
    if not rows:
        raise ValueError(f"{name}: empty group")
    observed = {}
    problems = []
    for n, row in enumerate(rows, start=1):
        label = f"{name}:{n}"
        if (row.get("source"), row.get("license")) != expected:
            raise ValueError(f"{label}: unapproved source or license")
        if row.get("status", "RESEARCH_ONLY") != "RESEARCH_ONLY":
            raise ValueError(f"{label}: unexpected record status")
        if name == "metals.jsonl" and not row.get("attribution"):
            raise ValueError(f"{label}: missing attribution")
        if name != "crypto.jsonl":
            continue
        pool = str(row.get("pool", "")).lower()
        block = row.get("block")
        asset = row.get("asset")
        if pool not in POOL_NAMES or POOL_NAMES[pool] != asset or type(block) is not int or block <= 0:
            raise ValueError(f"{label}: invalid asset, pool or block")
        if datetime.fromisoformat(row["ts"]).tzinfo is None:
            raise ValueError(f"{label}: timestamp must include a timezone")
        price = row.get("price")
        if (type(price) not in (float, int) or not math.isfinite(price)
                or not 0.0001 < price < 1_000_000):
            problems.append(f"{label}: invalid price for {asset} block {block}")
            continue
        previous = observed.setdefault((pool, block), price)
        if previous != price:
            problems.append(f"{label}: conflicting prices for {asset} block {block}")
    if problems:
        raise ValueError("; ".join(problems))


def encode_records(rows):
    return "".join(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n"
                   for r in rows).encode("utf-8")


def inspect_snapshot(directory):
    """Validate the exact bytes to be indexed, including their dataset manifest."""
    manifest = json.loads((directory / "manifest.json").read_bytes())
    files = manifest["files"]
    if (manifest["schema"] != "quotespring.data_manifest.v1"
            or len(files) != len(APPROVED) or {entry["name"] for entry in files} != set(APPROVED)):
        raise ValueError("unexpected manifest schema or groups")
    if {p.name for p in directory.glob("*.jsonl")} != set(APPROVED):
        raise ValueError("missing or unexpected JSONL groups")
    result = []
    for entry in files:
        name = entry["name"]
        data = (directory / name).read_bytes()
        if b"\r" in data or not data.endswith(b"\n"):
            raise ValueError(f"{name}: expected UTF-8 with LF line endings")
        rows = [json.loads(line) for line in data.decode("utf-8").split("\n")[:-1]]
        validate_records(name, rows)
        digest = hashlib.sha256(data).hexdigest()
        if entry["sha256"] != digest or entry["records"] != len(rows):
            raise ValueError(f"{name}: manifest hash or record count mismatch")
        result.append(dict(name=name, records=len(rows), sha256=digest, bytes=len(data)))
    return result
