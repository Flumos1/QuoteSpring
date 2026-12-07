"""Tests for SEC EDGAR Form 4 parsing (no network — pure XML parsing)."""
import pytest

from quotespring.equities import parse_form4_xml

SAMPLE_FORM4 = """<?xml version="1.0"?>
<ownershipDocument>
    <documentType>4</documentType>
    <issuer>
        <issuerCik>0000320193</issuerCik>
        <issuerName>Apple Inc.</issuerName>
        <issuerTradingSymbol>AAPL</issuerTradingSymbol>
    </issuer>
    <reportingOwner>
        <reportingOwnerId>
            <rptOwnerName>Newstead Jennifer</rptOwnerName>
        </reportingOwnerId>
    </reportingOwner>
    <nonDerivativeTable>
        <nonDerivativeTransaction>
            <transactionDate><value>2026-12-01</value></transactionDate>
            <transactionCoding>
                <transactionCode>S</transactionCode>
            </transactionCoding>
            <transactionAmounts>
                <transactionShares><value>2398</value></transactionShares>
                <transactionPricePerShare><value>350.93</value></transactionPricePerShare>
            </transactionAmounts>
        </nonDerivativeTransaction>
    </nonDerivativeTable>
</ownershipDocument>
"""


def test_parse_form4():
    recs = parse_form4_xml(SAMPLE_FORM4)
    assert len(recs) == 1
    r = recs[0]
    assert r["symbol"] == "AAPL"
    assert r["insider"] == "Newstead Jennifer"
    assert r["code"] == "S"
    assert r["shares"] == 2398
    assert r["price_per_share"] == 350.93
    assert r["license"] == "public domain (US government work)"


def test_parse_form4_empty():
    assert parse_form4_xml("<ownershipDocument></ownershipDocument>") == []
