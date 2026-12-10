"""QuoteSpring — FX and US bond yields from public-domain government sources.

Sources
-------
FX:    Federal Reserve H.10 Foreign Exchange Rates
       Board of Governors of the Federal Reserve System
       https://www.federalreserve.gov/releases/h10/
       License: public domain (US government work, 17 U.S.C. §105)
       Attribution: "Board of Governors of the Federal Reserve System"

Bonds: US Treasury Daily Par Yield Curve Rates
       U.S. Department of the Treasury
       https://home.treasury.gov/resource-center/data-chart-center/interest-rates/
       License: public domain (US government work, 17 U.S.C. §105)
       Attribution: "U.S. Department of the Treasury"

Both sources are in the public domain and may be redistributed freely with
attribution. Neither source requires an API key.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from typing import Optional

import requests

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_TIMEOUT = 30

# Fed H.10 HTML release — parses the current-week table
_FED_H10_URL = "https://www.federalreserve.gov/releases/h10/current"

# Treasury OData XML feed — one calendar year per request
_TREASURY_XML_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/"
    "interest-rates/pages/xml"
)

# H.10 currency pairs we extract; key = label used in output records
# Value = regex fragment to match the country name in the HTML table
_FX_PAIRS: dict[str, str] = {
    "EUR/USD": r"\*EMU MEMBERS",
    "GBP/USD": r"\*UNITED KINGDOM",
    "USD/JPY": r"JAPAN",
    "USD/CNY": r"CHINA, P\.R\.",
    "USD/CAD": r"CANADA",
    "AUD/USD": r"\*AUSTRALIA",
    "USD/CHF": r"SWITZERLAND",
}

# Treasury tenors we keep (OData field name → human label)
_BOND_TENORS: dict[str, str] = {
    "BC_3MONTH": "3M",
    "BC_2YEAR":  "2Y",
    "BC_5YEAR":  "5Y",
    "BC_10YEAR": "10Y",
    "BC_30YEAR": "30Y",
}


# ---------------------------------------------------------------------------
# Federal Reserve H.10 — FX rates
# ---------------------------------------------------------------------------

def _parse_h10_html(html: str) -> list[dict]:
    """Extract the most-recent daily rate for each pair from the H.10 HTML page.

    The page publishes one week of daily rates; we take the last non-empty
    column for each currency (most recent business day available).
    """
    # Locate the data table: rows look like
    #   COUNTRY   CURRENCY   val1   val2   val3   val4   val5
    # Lines with asterisk currencies quote as USD per unit; others are
    # units per USD.  We normalise everything to "units per 1 USD" for
    # consistency, noting the inversion for asterisk pairs.
    records: list[dict] = []

    release_m = re.search(r"Release Date:\s*([A-Za-z]+ \d+, \d{4})", html) or re.search(
        r"H\.10 - ([A-Za-z]+ \d+, \d{4})", html
    )
    release_date = release_m.group(1) if release_m else "unknown"

    # Column date headers (e.g. "Nov. 30", "Dec. 1") from the table head
    head_m = re.search(r"COUNTRY</th>(.*?)</thead>", html, re.S)
    day_headers = (
        [h.strip() for h in re.findall(r"<th[^>]*>([^<]*)</th>", head_m.group(1))][1:]
        if head_m else []
    )

    # Each data row: <tr><th ...>COUNTRY</th><td>CURRENCY</td><td>v1</td>...</tr>
    rows = re.findall(r"<tr>\s*<th[^>]*>([^<]*)</th>(.*?)</tr>", html, re.S)

    for label, country_re in _FX_PAIRS.items():
        row = next((r for r in rows if re.fullmatch(rf"\s*{country_re}\s*", r[0])), None)
        if row is None:
            continue
        cells = [c.strip() for c in re.findall(r"<td[^>]*>([^<]*)</td>", row[1])]
        if len(cells) < 2:
            continue
        values = cells[1:]
        # Most recent day with a value (skip "ND" = no data)
        idx = next((i for i in range(len(values) - 1, -1, -1)
                    if re.fullmatch(r"\d+(\.\d+)?", values[i])), None)
        if idx is None:
            continue
        rate = float(values[idx])
        day = day_headers[idx] if idx < len(day_headers) else ""

        # Asterisk rows are quoted as USD per 1 unit; others as units per 1 USD
        quote_direction = "USD_per_unit" if row[0].strip().startswith("*") else "units_per_USD"

        records.append({
            "pair": label,
            "rate": round(rate, 6),
            "quote_direction": quote_direction,
            "rate_day": day,
            "release_date": release_date,
            "source": "fed_h10",
            "license": "public domain (US government work)",
            "attribution": "Board of Governors of the Federal Reserve System",
        })

    return records


def fetch_fx_h10(timeout: int = _TIMEOUT) -> list[dict]:
    """Fetch the latest Fed H.10 FX rates.

    Returns a list of dicts, one per currency pair, with the most recent
    daily rate from the current weekly release.

    Public domain — no API key required.
    """
    r = requests.get(_FED_H10_URL, timeout=timeout)
    r.raise_for_status()
    return _parse_h10_html(r.text)


# ---------------------------------------------------------------------------
# US Treasury yield curve
# ---------------------------------------------------------------------------

_ODATA_NS = "http://www.w3.org/2005/Atom"
_ODATA_D_NS = "http://schemas.microsoft.com/ado/2007/08/dataservices"
_ODATA_M_NS = "http://schemas.microsoft.com/ado/2007/08/dataservices/metadata"


def _parse_treasury_xml(xml_text: str) -> list[dict]:
    """Parse Treasury OData XML feed into yield curve records."""
    root = ET.fromstring(xml_text)
    records: list[dict] = []

    for entry in root.findall(f"{{{_ODATA_NS}}}entry"):
        props = entry.find(
            f"{{{_ODATA_NS}}}content/{{{_ODATA_M_NS}}}properties"
        )
        if props is None:
            continue

        date_el = props.find(f"{{{_ODATA_D_NS}}}NEW_DATE")
        if date_el is None or not date_el.text:
            continue
        # "2026-01-02T00:00:00" → "2026-01-02"
        trade_date = date_el.text[:10]

        for field, tenor_label in _BOND_TENORS.items():
            el = props.find(f"{{{_ODATA_D_NS}}}{field}")
            if el is None or el.text is None:
                continue
            try:
                yield_pct = float(el.text)
            except ValueError:
                continue
            records.append({
                "date": trade_date,
                "tenor": tenor_label,
                "yield_pct": yield_pct,
                "source": "us_treasury_yield_curve",
                "license": "public domain (US government work)",
                "attribution": "U.S. Department of the Treasury",
            })

    return records


def fetch_treasury_yields(
    year: Optional[int] = None,
    timeout: int = _TIMEOUT,
) -> list[dict]:
    """Fetch US Treasury daily par yield curve rates for one calendar year.

    Args:
        year: Calendar year to fetch (defaults to current year).
        timeout: HTTP timeout in seconds.

    Returns a list of dicts with keys: date, tenor, yield_pct, source, license.
    Tenors returned: 3M, 2Y, 5Y, 10Y, 30Y.

    Public domain — no API key required.
    """
    if year is None:
        year = date.today().year
    params = {
        "data": "daily_treasury_yield_curve",
        "field_tdr_date_value": str(year),
    }
    r = requests.get(_TREASURY_XML_URL, params=params, timeout=timeout)
    r.raise_for_status()
    return _parse_treasury_xml(r.text)
