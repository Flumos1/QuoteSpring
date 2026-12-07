"""QuoteSpring — US equities via Alpha Vantage (research-only).

Alpha Vantage gives free OHLCV for US stocks with a free API key.
IMPORTANT: the free plan is "personal, non-commercial use only".
For commercial use a separate license is required (premium@alphavantage.co).

This module is RESEARCH_ONLY / NON_COMMERCIAL:
- used only for research and development, not for sale
- commercial licensing decision is deferred (see docs/07-us-equities.md)

Status: RESEARCH_ONLY (non-commercial).
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://www.alphavantage.co/query"

# Demo key works for testing (rate-limited: 25 req/day, 5 req/min).
DEMO_KEY = "demo"


def load_api_key() -> str:
    """Load the Alpha Vantage key from .env or environment variable.

    Priority: ALPHAVANTAGE_API_KEY env var > .env file > demo key.
    """
    env_key = os.environ.get("ALPHAVANTAGE_API_KEY")
    if env_key:
        return env_key
    env_path = Path(__file__).parent.parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("ALPHAVANTAGE_API_KEY="):
                return line.split("=", 1)[1].strip()
    return DEMO_KEY


def global_quote(symbol: str, api_key: str | None = None) -> dict:
    """Current quote for a US stock (GLOBAL_QUOTE).

    Returns normalized dict or {"error": ...} on failure/rate-limit.
    """
    key = api_key or load_api_key()
    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol,
        "apikey": key,
    }
    r = requests.get(BASE, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    gq = data.get("Global Quote", {})
    if not gq:
        return {"error": "no Global Quote", "raw": data}
    return {
        "symbol": gq.get("01. symbol"),
        "open": float(gq.get("02. open", 0)),
        "high": float(gq.get("03. high", 0)),
        "low": float(gq.get("04. low", 0)),
        "price": float(gq.get("05. price", 0)),
        "volume": int(gq.get("06. volume", 0)),
        "change_pct": gq.get("10. change percent"),
        "source": "alphavantage",
        "status": "RESEARCH_ONLY",
        "license": "non-commercial research only",
    }


def daily_series(symbol: str, api_key: str | None = None, outputsize: str = "compact") -> list[dict]:
    """Daily OHLCV time series (TIME_SERIES_DAILY).

    outputsize: "compact" (last 100 days) or "full" (full history, premium).
    Returns list of {date, open, high, low, close, volume}.
    """
    key = api_key or load_api_key()
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "apikey": key,
        "outputsize": outputsize,
    }
    r = requests.get(BASE, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    series = data.get("Time Series (Daily)", {})
    if not series:
        return [{"error": "no time series", "raw_note": data.get("Note", data.get("Information", ""))}]
    out = []
    for date, vals in sorted(series.items(), reverse=True):
        out.append({
            "date": date,
            "open": float(vals["1. open"]),
            "high": float(vals["2. high"]),
            "low": float(vals["3. low"]),
            "close": float(vals["4. close"]),
            "volume": int(vals["5. volume"]),
            "status": "RESEARCH_ONLY",
        })
    return out


def collect_us_stocks(symbols: list[str], api_key: str | None = None) -> list[dict]:
    """Collect current quotes for a list of US symbols (rate-limited)."""
    key = api_key or load_api_key()
    results = []
    for sym in symbols:
        try:
            q = global_quote(sym, key)
            results.append(q)
        except Exception as e:  # noqa: BLE001
            results.append({"symbol": sym, "error": str(e)})
        time.sleep(13)  # respect 5 req/min free-plan limit (13s = safe)
    return results
