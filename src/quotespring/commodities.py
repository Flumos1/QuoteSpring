"""QuoteSpring — commodities from open sources (no license required).

1. World Bank Pink Sheet (CC BY 4.0): monthly metal/energy/agri prices.
   Attribution: World Bank Commodity Markets Outlook.
   URL: https://www.worldbank.org/en/research/commodity-markets

2. EIA API (public domain, US government): oil, gas, energy daily prices.
   URL: https://www.eia.gov/opendata/

Status: RESEARCH_ONLY.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import requests

# ---------------------------------------------------------------------------
# Column indices in the 'Monthly Prices' sheet (0-based)
# Row 4 = commodity names, Row 5 = units, Row 6+ = data (date in col 0)
# ---------------------------------------------------------------------------
_METAL_COLS: dict[str, tuple[int, str]] = {
    "Aluminum":   (62, "$/mt"),
    "Iron ore":   (63, "$/dmtu"),
    "Copper":     (64, "$/mt"),
    "Lead":       (65, "$/mt"),
    "Tin":        (66, "$/mt"),
    "Nickel":     (67, "$/mt"),
    "Zinc":       (68, "$/mt"),
    "Gold":       (69, "$/troy oz"),
    "Platinum":   (70, "$/troy oz"),
    "Silver":     (71, "$/troy oz"),
}

_ENERGY_COLS: dict[str, tuple[int, str]] = {
    "Crude oil (avg)": (1,  "$/bbl"),
    "Crude oil Brent": (2,  "$/bbl"),
    "Crude oil WTI":   (4,  "$/bbl"),
    "Coal Australian": (5,  "$/mt"),
    "Natural gas US":  (7,  "$/mmbtu"),
    "Natural gas EU":  (8,  "$/mmbtu"),
    "LNG Japan":       (9,  "$/mmbtu"),
}

WB_XLSX_URL = (
    "https://thedocs.worldbank.org/en/doc/"
    "5d903e848db1d1b83e0ec8f744e55570-0350012021/related/"
    "CMO-Historical-Data-Monthly.xlsx"
)


def wb_pink_sheet_download(
    dest: str | Path = "data/CMO-Historical-Data-Monthly.xlsx",
    timeout: int = 60,
) -> Path:
    """Download the latest World Bank Pink Sheet xlsx.

    CC BY 4.0 — attribution required:
    World Bank, Commodity Markets Outlook (https://www.worldbank.org/en/research/commodity-markets)
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(WB_XLSX_URL, timeout=timeout)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return dest


def wb_pink_sheet_metals(
    path: str | Path = "data/CMO-Historical-Data-Monthly.xlsx",
    cols: Optional[dict[str, tuple[int, str]]] = None,
    latest_n: int = 12,
) -> list[dict]:
    """Parse World Bank Pink Sheet — metal prices.

    Returns list of records:
      {commodity, unit, date, price}
    sorted by commodity then date, most-recent *latest_n* months.

    CC BY 4.0 — attribution required.
    """
    import openpyxl  # optional dep

    if cols is None:
        cols = _METAL_COLS

    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    ws = wb["Monthly Prices"]
    # rows[0..3] = header text, rows[4] = names, rows[5] = units, rows[6+] = data
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    data_rows = rows[6:]
    result: list[dict] = []
    for commodity, (col_idx, unit) in cols.items():
        series: list[tuple[str, float]] = []
        for row in data_rows:
            if row[0] is None:
                continue
            raw = row[col_idx] if col_idx < len(row) else None
            if raw is None or raw == "…" or str(raw).strip() in ("", "…"):
                continue
            try:
                price = float(raw)
            except (ValueError, TypeError):
                continue
            series.append((str(row[0]), price))
        for date, price in series[-latest_n:]:
            result.append({"commodity": commodity, "unit": unit, "date": date, "price": price})

    return result


def wb_pink_sheet_energy(
    path: str | Path = "data/CMO-Historical-Data-Monthly.xlsx",
    latest_n: int = 12,
) -> list[dict]:
    """Parse World Bank Pink Sheet — energy prices.

    CC BY 4.0 — attribution required.
    """
    return wb_pink_sheet_metals(path=path, cols=_ENERGY_COLS, latest_n=latest_n)


def eia_series(api_key: str, series_id: str = "PET.RWTC.D") -> dict:
    """EIA API v2 — crude oil spot price WTI (public domain).

    Requires free API key from https://www.eia.gov/opendata/register.php

    series_id examples:
      PET.RWTC.D  — WTI crude oil daily spot price ($/bbl)
      PET.RBRTE.D — Brent crude oil daily spot price ($/bbl)
      NG.RNGWHHD.D — Henry Hub natural gas spot price ($/MMBtu)
    """
    url = f"https://api.eia.gov/v2/seriesid/{series_id}"
    r = requests.get(url, params={"api_key": api_key}, timeout=30)
    r.raise_for_status()
    return r.json()
