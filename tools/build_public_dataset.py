"""Build the public CC0 dataset for QuoteSpring-Data.

Collects clean quotes from public sources only:
- crypto: Ethereum Uniswap DEX (public blockchain)
- US equities: SEC EDGAR Form 4 insider transactions (public domain)
- metals: World Bank Pink Sheet (CC BY 4.0)

Excludes: Alpha Vantage prices (research-only, not for redistribution).

Status: RESEARCH_ONLY. Output is CC0.
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

PRICES = Path("data/prices.jsonl")
XLSX = Path("data/CMO-Historical-Data-Monthly.xlsx")
OUT = Path("data/public")


def _is_sane(rec: dict) -> bool:
    p = rec.get("price")
    if p is None:
        return False
    return 0.0001 < float(p) < 1_000_000


def build_crypto() -> list[dict]:
    if not PRICES.exists():
        return []
    out = []
    for line in PRICES.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if "price" in rec and _is_sane(rec):
            out.append({
                "ts": rec.get("ts"),
                "asset": rec.get("asset"),
                "price": round(float(rec["price"]), 6),
                "source": rec.get("source", "ethereum_uniswap_v3"),
                "license": "public blockchain data",
                "status": "RESEARCH_ONLY",
            })
    return out


def build_us_insiders() -> list[dict]:
    """SEC EDGAR Form 4 — insider transactions (public domain)."""
    from quotespring.equities import sec_insider_transactions, ticker_to_cik
    out = []
    for symbol in ("AAPL", "MSFT", "NVDA"):
        cik = ticker_to_cik(symbol)
        if not cik:
            continue
        try:
            recs = sec_insider_transactions(cik, limit=3)
        except Exception:  # noqa: BLE001
            continue
        out.extend(recs)
    return out


def build_metals() -> list[dict]:
    if not XLSX.exists():
        return []
    from quotespring.commodities import wb_pink_sheet_metals
    try:
        return wb_pink_sheet_metals(path=str(XLSX), latest_n=1)
    except Exception:  # noqa: BLE001
        return []


def write_jsonl(path: Path, records: list[dict]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    text = "\n".join(lines) + ("\n" if lines else "")
    path.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"schema": "quotespring.data_manifest.v1", "files": []}

    groups = {
        "crypto.jsonl": build_crypto(),
        "us_insiders.jsonl": build_us_insiders(),
        "metals.jsonl": build_metals(),
    }
    for name, records in groups.items():
        path = OUT / name
        h = write_jsonl(path, records)
        manifest["files"].append({"name": name, "records": len(records), "sha256": h})
        print(f"{name}: {len(records)} records, sha256={h[:16]}...")

    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nManifest: {OUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
