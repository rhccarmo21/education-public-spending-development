"""Tests for comparative descriptive analysis."""

import pytest

from education_public_spending_development.comparative_analysis import (
    association,
    matched_sample,
    safe_correlation,
)
from education_public_spending_development.exploratory_analysis import (
    FIELDS,
)


def test_perfect_correlation():
    assert safe_correlation([1, 2, 3], [2, 4, 6]) == 1.0


def test_undefined_correlation():
    assert safe_correlation([1, 1], [2, 3]) is None


def test_within_economy_association():
    rows = [
        {"entity_code": "A", "x": "1", "y": "2"},
        {"entity_code": "A", "x": "2", "y": "1"},
        {"entity_code": "B", "x": "10", "y": "11"},
        {"entity_code": "B", "x": "11", "y": "10"},
    ]

    result = association(rows, "x", "y")

    assert result["pooled_pearson_r"] > 0
    assert result["within_pearson_r"] == -1.0
    assert result["within_observations"] == 4


def test_matched_sample_rejects_missing_value():
    row = {
        "entity_code": "A",
        "year": "2020",
        **dict.fromkeys(FIELDS, "1"),
    }

    row[FIELDS[0]] = ""

    with pytest.raises(ValueError, match="Missing"):
        matched_sample([row], ["A"], 2020, 2020)
