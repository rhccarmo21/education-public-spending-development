"""Tests for reference dimensions."""

import pytest

from education_public_spending_development.reference_dimensions import (
    read_series,
    revise_entities,
)

RULE = {
    "FCS": {
        "expected_name": "Fragile situations",
        "previous_type": "unresolved",
        "entity_type": "aggregate",
    }
}


def test_documented_override():
    rows = [
        {
            "entity_code": "FCS",
            "entity_name_wdi": "Fragile situations",
            "entity_type": "unresolved",
        }
    ]

    result = revise_entities(rows, RULE)

    assert result[0]["entity_type"] == "aggregate"
    assert rows[0]["entity_type"] == "unresolved"


def test_unresolved_entity_rejected():
    rows = [
        {
            "entity_code": "XXX",
            "entity_type": "unresolved",
        }
    ]

    with pytest.raises(ValueError, match="Unresolved"):
        revise_entities(rows, {})


def test_override_precondition():
    rows = [
        {
            "entity_code": "FCS",
            "entity_name_wdi": "Different name",
            "entity_type": "unresolved",
        }
    ]

    with pytest.raises(ValueError, match="precondition"):
        revise_entities(rows, RULE)


def test_series_selection():
    raw = (
        b"Series Code,Indicator Name,Source\n"
        b"A,Indicator A,Source A\n"
        b"B,Indicator B,Source B\n"
    )

    result = read_series(raw, ["A"])

    assert set(result) == {"A"}
    assert result["A"]["Source"] == "Source A"


def test_missing_series():
    raw = b"Series Code,Indicator Name\nA,Indicator A\n"

    with pytest.raises(ValueError, match="Incomplete"):
        read_series(raw, ["B"])


def test_duplicate_series():
    raw = b"Series Code,Indicator Name\nA,Indicator A\nA,Indicator A\n"

    with pytest.raises(ValueError, match="Duplicate"):
        read_series(raw, ["A"])
