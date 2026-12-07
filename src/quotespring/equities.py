"""QuoteSpring — equities from open government sources (no license).

1. SEC EDGAR (public domain): company financial data via XBRL companyfacts.
2. SEC EDGAR Form 4 (public domain): insider transactions with real prices.
3. TWSE (Open Government Data License TW 1.0): daily OHLCV for Taiwan stocks.

Status: RESEARCH_ONLY. Data is public domain — reusable without license.
"""
import re

import requests

SEC_UA = "QuoteSpring research braimstill@gmail.com"


def sec_company_tickers() -> list[dict]:
    """SEC EDGAR — full company ticker list (public domain, JSON)."""
    url = "https://www.sec.gov/files/company_tickers.json"
    r = requests.get(url, headers={"User-Agent": SEC_UA}, timeout=30)
    r.raise_for_status()
    return list(r.json().values())


def ticker_to_cik(ticker: str) -> str | None:
    """Map a ticker to its SEC CIK via the public ticker list."""
    ticker = ticker.upper()
    for row in sec_company_tickers():
        if row.get("ticker", "").upper() == ticker:
            return str(row.get("cik_str", "")).zfill(10)
    return None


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


def parse_form4_xml(xml: str, limit: int = 50) -> list[dict]:
    """Parse a single SEC Form 4 XML into insider transaction records.

    Pure parsing — no network. Prices are public facts (US government work).
    """
    records: list[dict] = []
    sym_m = re.search(r"<issuerTradingSymbol>([^<]*)</issuerTradingSymbol>", xml)
    symbol = sym_m.group(1).strip() if sym_m else ""
    owner_m = re.search(r"<rptOwnerName>([^<]*)</rptOwnerName>", xml)
    owner = owner_m.group(1).strip() if owner_m else ""
    for block in re.findall(r"<nonDerivativeTransaction>(.*?)</nonDerivativeTransaction>", xml, re.S)[:limit]:
        code_m = re.search(r"<transactionCode>([^<]*)</transactionCode>", block)
        date_m = re.search(r"<transactionDate>\s*<value>([^<]*)</value>", block)
        shares_m = re.search(r"<transactionShares>\s*<value>([^<]*)</value>", block)
        price_m = re.search(r"<transactionPricePerShare>\s*<value>([^<]*)</value>", block)
        if not (code_m and price_m):
            continue
        try:
            price = float(price_m.group(1).strip().lstrip("$")) if price_m.group(1).strip() else None
        except ValueError:
            price = None
        records.append({
            "symbol": symbol,
            "insider": owner,
            "date": date_m.group(1).strip() if date_m else "",
            "code": code_m.group(1).strip(),
            "shares": int(float(shares_m.group(1).strip())) if shares_m and shares_m.group(1).strip() else None,
            "price_per_share": price,
            "source": "sec_edgar_form4",
            "status": "RESEARCH_ONLY",
            "license": "public domain (US government work)",
        })
    return records


def sec_insider_transactions(cik: str, limit: int = 10) -> list[dict]:
    """SEC EDGAR Form 4 — insider transactions with real prices (public domain).

    Each record: {symbol, insider, role, date, code, shares, price_per_share}.
    code: S=sale, P=purchase, A=grant, M=option exercise, etc.

    Prices here are real executed transaction prices — public facts,
    reusable without license (US government work).
    """
    cik_padded = cik.zfill(10)
    url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"
    r = requests.get(url, headers={"User-Agent": SEC_UA}, timeout=30)
    r.raise_for_status()
    data = r.json()
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accns = recent.get("accessionNumber", [])

    records: list[dict] = []
    processed = 0
    for i, form in enumerate(forms):
        if form != "4":
            continue
        if processed >= limit:
            break
        accn = accns[i].replace("-", "")
        # locate the raw Form 4 XML
        index_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn}/index.json"
        try:
            idx = requests.get(index_url, headers={"User-Agent": SEC_UA}, timeout=30).json()
            names = [it["name"] for it in idx["directory"]["item"]]
            xml_name = next((n for n in names if n.lower().endswith(".xml")), None)
            if not xml_name:
                continue
            xml = requests.get(
                f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn}/{xml_name}",
                headers={"User-Agent": SEC_UA}, timeout=30,
            ).text
        except Exception:  # noqa: BLE001
            continue
        processed += 1
        # issuer symbol
        sym_m = re.search(r"<issuerTradingSymbol>([^<]*)</issuerTradingSymbol>", xml)
        symbol = sym_m.group(1).strip() if sym_m else ""
        # reporting owner
        owner_m = re.search(r"<rptOwnerName>([^<]*)</rptOwnerName>", xml)
        owner = owner_m.group(1).strip() if owner_m else ""
        # each nonDerivativeTransaction block
        for block in re.findall(r"<nonDerivativeTransaction>(.*?)</nonDerivativeTransaction>", xml, re.S):
            code_m = re.search(r"<transactionCode>([^<]*)</transactionCode>", block)
            date_m = re.search(r"<transactionDate>\s*<value>([^<]*)</value>", block)
            shares_m = re.search(r"<transactionShares>\s*<value>([^<]*)</value>", block)
            price_m = re.search(r"<transactionPricePerShare>\s*<value>([^<]*)</value>", block)
            if not (code_m and price_m):
                continue
            try:
                price = float(price_m.group(1).strip().lstrip("$")) if price_m.group(1).strip() else None
            except ValueError:
                price = None
            records.append({
                "symbol": symbol,
                "insider": owner,
                "date": date_m.group(1).strip() if date_m else "",
                "code": code_m.group(1).strip(),
                "shares": int(float(shares_m.group(1).strip())) if shares_m and shares_m.group(1).strip() else None,
                "price_per_share": price,
                "source": "sec_edgar_form4",
                "status": "RESEARCH_ONLY",
                "license": "public domain (US government work)",
            })
    return records
