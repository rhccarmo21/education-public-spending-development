"""Tests for entity classification."""

import pytest

from education_public_spending_development.entity_dimension import (
    classify_entity,
)


@pytest.mark.parametrize(
    ("metadata", "expected"),
    [
        (
            {"region": {"id": "NA", "value": "Aggregates"}},
            "aggregate",
        ),
        (
            {"region": {"id": "LCN", "value": "Latin America"}},
            "individual_economy",
        ),
        (None, "unresolved"),
        ({}, "unresolved"),
        (
            {"region": {"id": "NA", "value": ""}},
            "unresolved",
        ),
        (
            {"region": {"id": "LCN", "value": "Aggregates"}},
            "unresolved",
        ),
    ],
)
def test_entity_classification(metadata, expected):
    assert classify_entity(metadata) == expected
