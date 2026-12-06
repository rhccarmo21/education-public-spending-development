"""Tests for WDI extraction and normalization."""

from io import StringIO

import pytest

from education_public_spending_development.wdi_pipeline import (
    extract_panel,
    normalize_value,
    summarize,
)

HEADER = "Country Name,Country Code,Indicator Name,Indicator Code,2000,2001\n"


def test_wide_to_long():
    source = StringIO(
        HEADER
        + "Brazil,BRA,Indicator A,TEST.A,1.20,2.30\n"
        + "Portugal,PRT,Indicator A,TEST.A,,4.50\n"
    )

    records = extract_panel(source, ["TEST.A"], 2000, 2001)

    assert len(records) == 4

    assert records[0] == (
        "BRA",
        "Brazil",
        "TEST.A",
        "Indicator A",
        2000,
        "1.20",
    )

    assert records[2][-1] == ""

    coverage = summarize(records)["TEST.A"]

    assert coverage["entities"] == 2
    assert coverage["observed_values"] == 3
    assert coverage["missing_values"] == 1
    assert coverage["missing_percentage"] == 25.0


def test_duplicate_source_key():
    row = "Brazil,BRA,Indicator A,TEST.A,1,2\n"

    source = StringIO(HEADER + row + row)

    with pytest.raises(ValueError, match="Duplicate"):
        extract_panel(source, ["TEST.A"], 2000, 2001)


def test_missing_entity_code():
    source = StringIO(HEADER + "High income,,Indicator A,TEST.A,1,2\n")

    with pytest.raises(ValueError, match="identity"):
        extract_panel(source, ["TEST.A"], 2000, 2001)


def test_missing_year():
    source = StringIO(HEADER + "Brazil,BRA,Indicator A,TEST.A,1,2\n")

    with pytest.raises(ValueError, match="year"):
        extract_panel(source, ["TEST.A"], 2000, 2002)


def test_missing_indicator():
    source = StringIO(HEADER + "Brazil,BRA,Indicator A,TEST.A,1,2\n")

    with pytest.raises(ValueError, match="indicators"):
        extract_panel(source, ["TEST.B"], 2000, 2001)


@pytest.mark.parametrize(
    "raw",
    ["invalid", "NaN", "Infinity"],
)
def test_invalid_numeric_value(raw):
    with pytest.raises(ValueError):
        normalize_value(raw)


@pytest.mark.parametrize("raw", ["", "..", " "])
def test_missing_value_preserved(raw):
    assert normalize_value(raw) == ""


def test_decimal_precision_preserved():
    value = "0.1234567890123456789"

    assert normalize_value(value) == value
