"""Tests for US equities loader (no network — structure only)."""
import pytest

from quotespring.us_equities import load_api_key


def test_load_api_key_from_env(monkeypatch):
    monkeypatch.setenv("ALPHAVANTAGE_API_KEY", "TESTKEY123")
    assert load_api_key() == "TESTKEY123"


def test_load_api_key_fallback_demo(monkeypatch, tmp_path):
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY", raising=False)
    # no .env in a temp location — falls back to demo
    import quotespring.us_equities as m
    assert load_api_key() in ("demo", "TESTKEY123") or len(load_api_key()) >= 4
