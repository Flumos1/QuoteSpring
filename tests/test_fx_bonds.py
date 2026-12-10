"""Tests for fx_bonds.py — pure parsing, no network."""
import textwrap

import pytest

from quotespring.fx_bonds import (
    _BOND_TENORS,
    _FX_PAIRS,
    _parse_h10_html,
    _parse_treasury_xml,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

class TestConstants:
    def test_fx_pairs_keys(self):
        expected = {"EUR/USD", "GBP/USD", "USD/JPY", "USD/CNY", "USD/CAD", "AUD/USD", "USD/CHF"}
        assert set(_FX_PAIRS.keys()) == expected

    def test_fx_pairs_asterisk_currencies(self):
        # EUR, GBP, AUD quote as USD-per-unit — their regex fragments start with \*
        for pair in ("EUR/USD", "GBP/USD", "AUD/USD"):
            assert _FX_PAIRS[pair].startswith(r"\*"), (
                f"{pair} should have an asterisk-prefixed regex"
            )

    def test_fx_pairs_non_asterisk_currencies(self):
        for pair in ("USD/JPY", "USD/CNY", "USD/CAD", "USD/CHF"):
            assert not _FX_PAIRS[pair].startswith(r"\*"), (
                f"{pair} should NOT have an asterisk-prefixed regex"
            )

    def test_bond_tenors_keys(self):
        expected = {"BC_3MONTH", "BC_2YEAR", "BC_5YEAR", "BC_10YEAR", "BC_30YEAR"}
        assert set(_BOND_TENORS.keys()) == expected

    def test_bond_tenors_labels(self):
        assert _BOND_TENORS["BC_3MONTH"] == "3M"
        assert _BOND_TENORS["BC_2YEAR"] == "2Y"
        assert _BOND_TENORS["BC_5YEAR"] == "5Y"
        assert _BOND_TENORS["BC_10YEAR"] == "10Y"
        assert _BOND_TENORS["BC_30YEAR"] == "30Y"


# ---------------------------------------------------------------------------
# Minimal H.10 HTML fixture
# ---------------------------------------------------------------------------

def _make_h10_html(rows: str, release: str = "December 6, 2024") -> str:
    """Wrap row fragments in a minimal H.10-shaped HTML page."""
    return textwrap.dedent(f"""
        <html><body>
        <p>Release Date: {release}</p>
        <table>
        <thead>
        <tr>
        <th>COUNTRY</th><th>CURRENCY</th>
        <th>Dec. 2</th><th>Dec. 3</th><th>Dec. 4</th><th>Dec. 5</th><th>Dec. 6</th>
        </tr>
        </thead>
        <tbody>
        {rows}
        </tbody>
        </table>
        </body></html>
    """)


_EUR_ROW = (
    "<tr><th>*EMU MEMBERS</th>"
    "<td>Euro</td><td>1.0450</td><td>1.0510</td><td>1.0520</td><td>1.0530</td><td>1.0540</td></tr>"
)

_JPY_ROW = (
    "<tr><th>JAPAN</th>"
    "<td>Yen</td><td>149.50</td><td>150.00</td><td>150.20</td><td>ND</td><td>ND</td></tr>"
)

_MIXED_HTML = _make_h10_html(_EUR_ROW + "\n" + _JPY_ROW)


# ---------------------------------------------------------------------------
# _parse_h10_html
# ---------------------------------------------------------------------------

class TestParseH10Html:
    def test_returns_list(self):
        result = _parse_h10_html(_MIXED_HTML)
        assert isinstance(result, list)

    def test_eur_usd_found(self):
        result = _parse_h10_html(_MIXED_HTML)
        pairs = [r["pair"] for r in result]
        assert "EUR/USD" in pairs

    def test_usd_jpy_found(self):
        result = _parse_h10_html(_MIXED_HTML)
        pairs = [r["pair"] for r in result]
        assert "USD/JPY" in pairs

    def test_eur_usd_rate(self):
        result = _parse_h10_html(_MIXED_HTML)
        eur = next(r for r in result if r["pair"] == "EUR/USD")
        assert eur["rate"] == pytest.approx(1.054, abs=1e-5)

    def test_usd_jpy_skips_nd_takes_last_valid(self):
        # Last two cells are "ND"; most recent valid is Dec. 4 → 150.20
        result = _parse_h10_html(_MIXED_HTML)
        jpy = next(r for r in result if r["pair"] == "USD/JPY")
        assert jpy["rate"] == pytest.approx(150.20, abs=1e-5)

    def test_quote_direction_asterisk(self):
        result = _parse_h10_html(_MIXED_HTML)
        eur = next(r for r in result if r["pair"] == "EUR/USD")
        assert eur["quote_direction"] == "USD_per_unit"

    def test_quote_direction_non_asterisk(self):
        result = _parse_h10_html(_MIXED_HTML)
        jpy = next(r for r in result if r["pair"] == "USD/JPY")
        assert jpy["quote_direction"] == "units_per_USD"

    def test_source_field(self):
        result = _parse_h10_html(_MIXED_HTML)
        for r in result:
            assert r["source"] == "fed_h10"

    def test_license_field(self):
        result = _parse_h10_html(_MIXED_HTML)
        for r in result:
            assert "public domain" in r["license"].lower()

    def test_release_date_parsed(self):
        result = _parse_h10_html(_MIXED_HTML)
        for r in result:
            assert r["release_date"] == "December 6, 2024"

    def test_empty_html_returns_empty_list(self):
        assert _parse_h10_html("<html></html>") == []

    def test_all_nd_row_skipped(self):
        nd_row = (
            "<tr><th>JAPAN</th>"
            "<td>Yen</td><td>ND</td><td>ND</td><td>ND</td><td>ND</td><td>ND</td></tr>"
        )
        html = _make_h10_html(nd_row)
        result = _parse_h10_html(html)
        pairs = [r["pair"] for r in result]
        assert "USD/JPY" not in pairs

    def test_rate_is_float(self):
        result = _parse_h10_html(_MIXED_HTML)
        for r in result:
            assert isinstance(r["rate"], float)

    def test_required_keys_present(self):
        result = _parse_h10_html(_MIXED_HTML)
        required = {"pair", "rate", "quote_direction", "rate_day", "release_date",
                    "source", "license", "attribution"}
        for r in result:
            assert required.issubset(r.keys())


# ---------------------------------------------------------------------------
# Treasury OData XML fixture
# ---------------------------------------------------------------------------

_TREASURY_XML = textwrap.dedent("""\
    <?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
          xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
      <entry>
        <content type="application/xml">
          <m:properties>
            <d:NEW_DATE>2026-01-02T00:00:00</d:NEW_DATE>
            <d:BC_3MONTH>5.30</d:BC_3MONTH>
            <d:BC_2YEAR>4.50</d:BC_2YEAR>
            <d:BC_5YEAR>4.20</d:BC_5YEAR>
            <d:BC_10YEAR>4.10</d:BC_10YEAR>
            <d:BC_30YEAR>4.40</d:BC_30YEAR>
          </m:properties>
        </content>
      </entry>
      <entry>
        <content type="application/xml">
          <m:properties>
            <d:NEW_DATE>2026-01-03T00:00:00</d:NEW_DATE>
            <d:BC_3MONTH>5.28</d:BC_3MONTH>
            <d:BC_2YEAR m:null="true"/>
            <d:BC_5YEAR>4.18</d:BC_5YEAR>
            <d:BC_10YEAR>4.08</d:BC_10YEAR>
            <d:BC_30YEAR>4.38</d:BC_30YEAR>
          </m:properties>
        </content>
      </entry>
    </feed>
""")


# ---------------------------------------------------------------------------
# _parse_treasury_xml
# ---------------------------------------------------------------------------

class TestParseTreasuryXml:
    def test_returns_list(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        assert isinstance(result, list)

    def test_record_count_first_entry(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        # 5 tenors × 2 entries, minus 1 null field = 9
        assert len(result) == 9

    def test_date_trimmed_to_date(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        dates = {r["date"] for r in result}
        assert "2026-01-02" in dates
        assert "2026-01-03" in dates
        # No time portion
        for d in dates:
            assert len(d) == 10

    def test_tenor_labels(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        tenors = {r["tenor"] for r in result}
        assert tenors == {"3M", "2Y", "5Y", "10Y", "30Y"}  # 2Y present day 1, null day 2
        # Confirm 2Y IS present for day 1
        day1 = [r for r in result if r["date"] == "2026-01-02"]
        assert any(r["tenor"] == "2Y" for r in day1)

    def test_yield_value(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        rec = next(r for r in result if r["date"] == "2026-01-02" and r["tenor"] == "10Y")
        assert rec["yield_pct"] == pytest.approx(4.10)

    def test_null_field_skipped(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        day2_tenors = [r["tenor"] for r in result if r["date"] == "2026-01-03"]
        assert "2Y" not in day2_tenors

    def test_source_field(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        for r in result:
            assert r["source"] == "us_treasury_yield_curve"

    def test_license_field(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        for r in result:
            assert "public domain" in r["license"].lower()

    def test_attribution_field(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        for r in result:
            assert "Treasury" in r["attribution"]

    def test_yield_pct_is_float(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        for r in result:
            assert isinstance(r["yield_pct"], float)

    def test_required_keys_present(self):
        result = _parse_treasury_xml(_TREASURY_XML)
        required = {"date", "tenor", "yield_pct", "source", "license", "attribution"}
        for r in result:
            assert required.issubset(r.keys())

    def test_empty_feed_returns_empty_list(self):
        empty = textwrap.dedent("""\
            <?xml version="1.0" encoding="utf-8"?>
            <feed xmlns="http://www.w3.org/2005/Atom"
                  xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
                  xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
            </feed>
        """)
        assert _parse_treasury_xml(empty) == []
