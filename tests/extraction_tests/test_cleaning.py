"""Extraction tests: messy text in, clean values out."""
import pytest

from extraction.normalizers.cleaning import parse_date, parse_discount, parse_price


@pytest.mark.parametrize("text,expected", [
    ("Up to 15% off", ("percent", 15.0)),
    ("10% off", ("percent", 10.0)),
    ("Flat Rs 2,000 off", ("flat", 2000.0)),
    ("Special price, see details", (None, None)),
])
def test_parse_discount(text, expected):
    assert parse_discount(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Valid till 31 Dec 2026", "2026-12-31"),
    ("Valid till 10 December 2026", "2026-12-10"),
    ("Valid till 99 Foo 2026", None),
    ("Dates to be announced", None),
])
def test_parse_date(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Rs 6,500 per night", 6500.0),
    ("Rs. 4800", 4800.0),
    ("Price on request", None),
])
def test_parse_price(text, expected):
    assert parse_price(text) == expected
