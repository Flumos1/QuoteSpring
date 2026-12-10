"""Build the public CC0 dataset for QuoteSpring-Data.

Collects clean quotes from public sources only:
- crypto:      Ethereum Uniswap DEX (public blockchain)
- us_insiders: SEC EDGAR Form 4 insider transactions (public domain)
- metals:      World Bank Pink Sheet (CC BY 4.0)
- fx:          Federal Reserve H.10 Foreign Exchange Rates (public domain)
- bonds:       US Treasury Daily Par Yield Curve (public domain)

Excludes: Alpha Vantage prices (research-only, not for redistribution).

Output is CC0.
"""
from __future__ import annotations

import json
import hashlib
from datetime import date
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


def build_fx() -> list[dict]:
    """Federal Reserve H.10 — weekly FX rates (public domain).

    Fetches the current weekly release. Covers 7 major pairs vs USD.
    Public domain US government work — redistribution allowed with attribution.
    Attribution: Board of Governors of the Federal Reserve System.
    """
    from quotespring.fx_bonds import fetch_fx_h10
    try:
        return fetch_fx_h10()
    except Exception as exc:  # noqa: BLE001
        print(f"  [fx] BLOCKED or error: {exc}")
        return []


def build_bonds() -> list[dict]:
    """US Treasury Daily Par Yield Curve — current year (public domain).

    Fetches 5 tenors (3M, 2Y, 5Y, 10Y, 30Y) for the current calendar year.
    Public domain US government work — redistribution allowed with attribution.
    Attribution: U.S. Department of the Treasury.
    """
    from quotespring.fx_bonds import fetch_treasury_yields
    try:
        return fetch_treasury_yields(year=date.today().year)
    except Exception as exc:  # noqa: BLE001
        print(f"  [bonds] BLOCKED or error: {exc}")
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
        "crypto.jsonl":      build_crypto(),
        "us_insiders.jsonl": build_us_insiders(),
        "metals.jsonl":      build_metals(),
        "fx.jsonl":          build_fx(),
        "bonds.jsonl":       build_bonds(),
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
