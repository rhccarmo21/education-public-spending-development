"""Evaluate sample availability and descriptive statistics."""

import csv
import io
import json
from collections import Counter
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

from .analytical_panel import VARIABLES
from .entity_dimension import write_bundle
from .paths import get_project_root
from .reference_dimensions import json_bytes, require
from .wdi_pipeline import sha256

FIELDS = tuple(VARIABLES.values())

WINDOWS = (
    (2000, 2023),
    (2000, 2021),
    (2010, 2021),
)

EXPECTED_SHA = "a8fb7a7222f0854c1dea2f4982e39cba6b462cdb85643f25e652317dca43727e"


def read_rows(path):
    """Read a CSV file."""
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def select_rows(rows, fields):
    """Select observations with the required values."""
    return [row for row in rows if all(row[field] != "" for field in fields)]


def fixed_cohort(rows, fields, years):
    """Identify economies with observations in every year."""
    years = set(years)
    available = {}

    for row in select_rows(rows, fields):
        year = int(row["year"])

        if year in years:
            available.setdefault(row["entity_code"], set()).add(year)

    return {
        code for code, observed_years in available.items() if observed_years == years
    }


def sample_profile(rows, fields, start, end):
    """Describe the availability of a specific sample."""
    subset = [row for row in rows if start <= int(row["year"]) <= end]

    eligible = select_rows(subset, fields)

    cohort = fixed_cohort(subset, fields, range(start, end + 1))

    return {
        "start_year": start,
        "end_year": end,
        "variables": "|".join(fields),
        "potential_rows": len(subset),
        "available_rows": len(eligible),
        "availability_pct": round(100 * len(eligible) / len(subset), 4)
        if subset
        else None,
        "economies_with_data": len({row["entity_code"] for row in eligible}),
        "economies_complete_every_year": len(cohort),
        "balanced_sample_rows": len(cohort) * (end - start + 1),
    }


def numeric_median(rows, field):
    """Calculate an unweighted median without imputation."""
    values = [Decimal(row[field]) for row in rows if row[field] != ""]

    return str(median(values)) if values else ""


def annual_statistics(rows, field, start, end):
    """Compare available-case and fixed-cohort medians."""
    cohort = fixed_cohort(rows, (field,), range(start, end + 1))

    result = []

    for year in range(start, end + 1):
        available = [
            row for row in rows if int(row["year"]) == year and row[field] != ""
        ]

        fixed = [row for row in available if row["entity_code"] in cohort]

        require(
            len(fixed) == len(cohort),
            "Fixed cohort coverage mismatch",
        )

        result.append(
            {
                "window_start": start,
                "window_end": end,
                "year": year,
                "variable": field,
                "available_economies": len(available),
                "available_case_median": numeric_median(available, field),
                "fixed_cohort_economies": len(fixed),
                "fixed_cohort_median": numeric_median(fixed, field),
            }
        )

    return result


def csv_bytes(rows):
    """Serialize a table deterministically."""
    buffer = io.StringIO(newline="")

    writer = csv.DictWriter(
        buffer,
        fieldnames=list(rows[0]),
        lineterminator="\n",
    )

    writer.writeheader()
    writer.writerows(rows)

    return buffer.getvalue().encode("utf-8")


def main():
    """Audit the panel and generate exploratory products."""
    project = get_project_root()

    source = project / "data/processed/wdi-analytical-v1" / "economy-year-panel.csv"

    require(
        sha256(source) == EXPECTED_SHA,
        "Analytical panel integrity failed",
    )

    rows = read_rows(source)

    dimension = read_rows(
        project / "data/processed/wdi-reference-v1" / "dim-entity.csv"
    )

    economies = {
        row["entity_code"]
        for row in dimension
        if row["entity_type"] == "individual_economy"
    }

    keys = {(row["entity_code"], int(row["year"])) for row in rows}

    expected_keys = {(code, year) for code in economies for year in range(2000, 2024)}

    require(
        len(rows) == len(keys) == 5208
        and keys == expected_keys
        and len(economies) == 217,
        "Economy-year grid mismatch",
    )

    facts = read_rows(project / "data/processed/wdi-panel-v1" / "wdi-panel.csv")

    lookup = {}

    for fact in facts:
        key = (
            fact["entity_code"],
            int(fact["year"]),
            fact["indicator_code"],
        )

        require(key not in lookup, "Duplicate fact")
        lookup[key] = fact["value"]

    require(len(lookup) == 25536, "Fact count mismatch")

    checked = 0

    for row in rows:
        for indicator, field in VARIABLES.items():
            key = (
                row["entity_code"],
                int(row["year"]),
                indicator,
            )

            require(
                lookup[key] == row[field],
                f"Analytical value mismatch: {key}",
            )

            checked += 1

    require(checked == 20832, "Cell count mismatch")

    print("Analytical cells reconciled:", checked)

    missing = Counter(field for row in rows for field in FIELDS if row[field] == "")

    require(
        sum(missing.values()) == 4343,
        "Missing value count mismatch",
    )

    require(
        len(select_rows(rows, FIELDS)) == 2547,
        "Complete-case count mismatch",
    )

    combinations_to_check = [
        *((field,) for field in FIELDS),
        *combinations(FIELDS, 2),
        FIELDS,
    ]

    samples = [
        sample_profile(rows, fields, start, end)
        for start, end in WINDOWS
        for fields in combinations_to_check
    ]

    statistics = [
        record
        for start, end in WINDOWS
        for field in FIELDS
        for record in annual_statistics(rows, field, start, end)
    ]

    require(len(samples) == 33, "Sample profile count")
    require(len(statistics) == 232, "Statistics count")

    selected_codes = (
        "BRA",
        "PRT",
        "ESP",
        "USA",
        "DEU",
        "FIN",
        "KOR",
        "CHN",
    )

    complete_years = {
        code: sorted(
            int(row["year"])
            for row in select_rows(rows, FIELDS)
            if row["entity_code"] == code
        )
        for code in selected_codes
    }

    common_years = sorted(
        set.intersection(*(set(years) for years in complete_years.values()))
    )

    report = {
        "schema_version": "1.0",
        "analytical_panel_sha256": EXPECTED_SHA,
        "pipeline_sha256": sha256(Path(__file__)),
        "lockfile_sha256": sha256(project / "uv.lock"),
        "cells_reconciled": checked,
        "cell_mismatches": 0,
        "economies": len(economies),
        "rows": len(rows),
        "complete_rows": 2547,
        "missing_cells": dict(missing),
        "windows": WINDOWS,
        "sample_profiles": samples,
        "selected_economies_complete_years": complete_years,
        "common_complete_years": common_years,
        "annual_statistics": {
            "records": len(statistics),
            "measure": "unweighted_median",
            "fixed_cohort_composition": ("indicator_and_window_specific"),
        },
        "missing_values_imputed": False,
        "population_weighting_applied": False,
        "causal_inference": False,
        "ppp_reference_year": 2021,
        "ppp_reference_status": "provisional",
        "publication_approval": False,
    }

    require(
        sha256(source) == EXPECTED_SHA,
        "Source changed during analysis",
    )

    output = project / "reports/outputs/wdi-exploratory-v1"

    write_bundle(
        output,
        {
            "sample-coverage.csv": csv_bytes(samples),
            "annual-statistics.csv": csv_bytes(statistics),
            "coverage-report.json": json_bytes(report),
        },
    )

    print("\nSAMPLE PROFILES")

    for record in samples:
        print(json.dumps(record, ensure_ascii=False))

    print("\nSELECTED ECONOMIES - COMPLETE YEARS")
    print(json.dumps(complete_years, indent=2))

    print("\nCOMMON COMPLETE YEARS")
    print(common_years)

    print("\nANNUAL DESCRIPTIVE STATISTICS")

    for record in statistics:
        if (
            record["window_start"] == 2000
            and record["window_end"] == 2023
            and record["year"] in {2000, 2010, 2021, 2023}
        ):
            print(json.dumps(record))

    print("\nSample profiles:", len(samples))
    print("Annual statistics:", len(statistics))
    print("Output:", output)
    print("RESULT: EXPLORATORY ANALYSIS COMPLETED")


if __name__ == "__main__":
    main()
