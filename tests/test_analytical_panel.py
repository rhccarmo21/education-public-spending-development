"""Tests for the economy-year analytical panel."""

import pytest

from education_public_spending_development.analytical_panel import (
    VARIABLES,
    build_panel,
    describe_panel,
)


def sample():
    entities = {
        "BRA": {
            "entity_name_wdi": "Brazil",
            "entity_type": "individual_economy",
        },
        "WLD": {
            "entity_name_wdi": "World",
            "entity_type": "aggregate",
        },
    }

    facts = [
        {
            "entity_code": code,
            "indicator_code": indicator,
            "year": "2020",
            "value": "5.25",
        }
        for code in entities
        for indicator in VARIABLES
    ]

    return facts, entities


def test_aggregate_exclusion():
    facts, entities = sample()
    rows = build_panel(facts, entities, [2020])

    assert len(rows) == 1
    assert rows[0]["entity_code"] == "BRA"


def test_missing_value_preservation():
    facts, entities = sample()
    facts[0]["value"] = ""

    rows = build_panel(facts, entities, [2020])

    report = describe_panel(rows)

    assert report["missing_cells"] == 1
    assert report["complete_rows"] == 0
    assert report["incomplete_rows"] == 1


def test_complete_case_count():
    facts, entities = sample()
    rows = build_panel(facts, entities, [2020])

    assert describe_panel(rows)["complete_rows"] == 1


def test_duplicate_observation():
    facts, entities = sample()
    facts.append(facts[0])

    with pytest.raises(ValueError, match="Duplicate"):
        build_panel(facts, entities, [2020])


def test_incomplete_grid():
    facts, entities = sample()

    with pytest.raises(ValueError, match="Incomplete"):
        build_panel(facts[:-1], entities, [2020])


def test_unresolved_entity():
    facts, entities = sample()
    entities["WLD"]["entity_type"] = "unresolved"

    with pytest.raises(ValueError, match="Unresolved"):
        build_panel(facts, entities, [2020])


def test_enrollment_above_100_is_valid():
    facts, entities = sample()

    for fact in facts:
        if fact["indicator_code"] == "SE.SEC.ENRR":
            fact["value"] = "110"

    rows = build_panel(facts, entities, [2020])

    assert describe_panel(rows)["flagged_value_count"] == 0


def test_negative_expenditure_flagged():
    facts, entities = sample()
    facts[0]["value"] = "-1"

    rows = build_panel(facts, entities, [2020])

    report = describe_panel(rows)

    assert report["flagged_value_count"] == 1
    assert report["flagged_values"][0]["value"] == "-1"
    assert rows[0]["education_expenditure_pct_gdp"] == "-1"
