"""QuoteSpring — equities from open government sources (no license).

1. SEC EDGAR (public domain): company financial data via XBRL companyfacts.
2. TWSE (Open Government Data License TW 1.0): daily OHLCV for Taiwan stocks.

Status: RESEARCH_ONLY.
"""
import requests

SEC_UA = "QuoteSpring research braimstill@gmail.com"


def sec_company_tickers() -> list[dict]:
    """SEC EDGAR — full company ticker list (public domain, JSON)."""
    url = "https://www.sec.gov/files/company_tickers.json"
    r = requests.get(url, headers={"User-Agent": SEC_UA}, timeout=30)
    r.raise_for_status()
    return list(r.json().values())


def sec_company_facts(cik: str) -> dict:
    """SEC EDGAR — XBRL company facts for a CIK (public domain)."""
    cik_padded = cik.zfill(10)
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_padded}.json"
    r = requests.get(url, headers={"User-Agent": SEC_UA}, timeout=30)
    r.raise_for_status()
    return r.json()


def twse_daily_all() -> list[dict]:
    """TWSE — all stocks daily quotes (Open Government Data License TW 1.0)."""
    url = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()
