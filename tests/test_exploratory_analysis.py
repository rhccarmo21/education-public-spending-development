"""Tests for availability and exploratory statistics."""

from education_public_spending_development.exploratory_analysis import (
    annual_statistics,
    fixed_cohort,
    numeric_median,
    sample_profile,
)


def sample():
    return [
        {"entity_code": "A", "year": "2020", "x": "10"},
        {"entity_code": "A", "year": "2021", "x": "20"},
        {"entity_code": "B", "year": "2020", "x": "100"},
        {"entity_code": "B", "year": "2021", "x": ""},
    ]


def test_sample_availability():
    result = sample_profile(sample(), ("x",), 2020, 2021)

    assert result["potential_rows"] == 4
    assert result["available_rows"] == 3
    assert result["availability_pct"] == 75.0


def test_fixed_cohort():
    assert fixed_cohort(sample(), ("x",), [2020, 2021]) == {"A"}


def test_median_preserves_missingness():
    assert numeric_median(sample(), "x") == "20"

    assert numeric_median([{"x": ""}], "x") == ""


def test_composition_effect():
    result = annual_statistics(sample(), "x", 2020, 2021)

    assert result[0]["available_case_median"] == "55"
    assert result[0]["fixed_cohort_median"] == "10"
    assert result[1]["fixed_cohort_median"] == "20"
