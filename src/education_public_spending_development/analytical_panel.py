"""Build an economy-year analytical panel."""

import csv
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from .entity_dimension import write_bundle
from .paths import get_project_root
from .reference_dimensions import json_bytes, require
from .wdi_pipeline import sha256

VARIABLES = {
    "SE.XPD.TOTL.GD.ZS": "education_expenditure_pct_gdp",
    "SE.SEC.ENRR": "secondary_enrollment_gross_pct",
    "NY.GDP.PCAP.PP.KD": "gdp_per_capita_ppp_constant",
    "NY.GDP.MKTP.KD.ZG": "gdp_growth_pct",
}

PANEL_SHA = "f61694209e86ac6f4ba9f5edac7d19ea20c4b3f32d341a52f31191a3b81eeadd"

ENTITY_SHA = "67221cb40298b3c5658991a3e6f0b02587ce7f9bab579dfb8d79592872f089b8"

INDICATOR_SHA = "d50f6ae56d2c436752c3d72f4b25a6c28367e0c73da98f1919067246511d2a10"


def build_panel(facts, entities, years):
    """Pivot observations without imputing missing values."""
    years = set(years)

    require(
        all(
            item["entity_type"] in {"individual_economy", "aggregate"}
            for item in entities.values()
        ),
        "Unresolved entity",
    )

    economies = {
        code: item
        for code, item in entities.items()
        if item["entity_type"] == "individual_economy"
    }

    rows = {}
    seen = set()

    for fact in facts:
        code = fact["entity_code"]
        indicator = fact["indicator_code"]
        year = int(fact["year"])

        require(
            code in entities and indicator in VARIABLES and year in years,
            "Unexpected observation reference",
        )

        key = (code, year, indicator)

        require(key not in seen, "Duplicate observation")
        seen.add(key)

        value = fact["value"]

        if value != "":
            require(
                Decimal(value).is_finite(),
                "Non-finite observation",
            )

        if code not in economies:
            continue

        row = rows.setdefault(
            (code, year),
            {
                "entity_code": code,
                "entity_name": economies[code]["entity_name_wdi"],
                "year": year,
            },
        )

        row[VARIABLES[indicator]] = value

    expected = len(entities) * len(years) * len(VARIABLES)

    require(
        len(seen) == expected,
        "Incomplete source grid",
    )

    require(
        len(rows) == len(economies) * len(years),
        "Incomplete economy-year grid",
    )

    result = []

    for key in sorted(rows):
        row = rows[key]

        require(
            all(name in row for name in VARIABLES.values()),
            "Incomplete indicator structure",
        )

        result.append(row)

    return result


def describe_panel(rows):
    """Profile completeness and flag potential anomalies."""
    fields = list(VARIABLES.values())

    missing = Counter()
    patterns = Counter()
    by_year = defaultdict(Counter)
    by_economy = defaultdict(Counter)
    flags = []

    complete = 0

    for row in rows:
        code = row["entity_code"]
        year = str(row["year"])

        absent = [field for field in fields if row[field] == ""]

        missing.update(absent)

        pattern = "".join("0" if field in absent else "1" for field in fields)

        patterns[pattern] += 1

        for group in (by_year[year], by_economy[code]):
            group["rows"] += 1
            group["missing_cells"] += len(absent)

            if not absent:
                group["complete_rows"] += 1

            for field in absent:
                group[f"missing_{field}"] += 1

        if not absent:
            complete += 1

        for field in fields:
            raw = row[field]

            if raw == "":
                continue

            value = Decimal(raw)
            reason = None

            if field == "education_expenditure_pct_gdp":
                if value < 0 or value > 100:
                    reason = "expenditure_outside_0_100"

            elif field == "secondary_enrollment_gross_pct":
                if value < 0:
                    reason = "negative_enrollment"

            elif field == "gdp_per_capita_ppp_constant":
                if value <= 0:
                    reason = "nonpositive_gdp_per_capita"

            elif field == "gdp_growth_pct" and value <= -100:
                reason = "growth_at_or_below_minus_100"

            if reason:
                flags.append(
                    {
                        "entity_code": code,
                        "year": int(year),
                        "variable": field,
                        "value": raw,
                        "reason": reason,
                    }
                )

    return {
        "rows": len(rows),
        "variables": fields,
        "potential_cells": len(rows) * len(fields),
        "missing_cells": sum(missing.values()),
        "complete_rows": complete,
        "incomplete_rows": len(rows) - complete,
        "missing_by_variable": {field: missing[field] for field in fields},
        "availability_patterns": dict(patterns),
        "coverage_by_year": {
            key: dict(value) for key, value in sorted(by_year.items())
        },
        "coverage_by_economy": {
            key: dict(value) for key, value in sorted(by_economy.items())
        },
        "flagged_values": flags,
        "flagged_value_count": len(flags),
    }


def main():
    """Build and publish a versioned analytical dataset."""
    project = get_project_root()
    base = project / "data/processed"

    panel = base / "wdi-panel-v1/wdi-panel.csv"
    entities_file = base / "wdi-reference-v1/dim-entity.csv"
    indicators_file = base / "wdi-reference-v1/dim-indicator.json"

    controls = {
        panel: PANEL_SHA,
        entities_file: ENTITY_SHA,
        indicators_file: INDICATOR_SHA,
    }

    for path, expected in controls.items():
        require(
            sha256(path) == expected,
            f"Input integrity failed: {path.name}",
        )

    with entities_file.open(encoding="utf-8", newline="") as stream:
        entities = {}

        for row in csv.DictReader(stream):
            code = row["entity_code"]

            require(
                bool(code) and code not in entities,
                "Invalid entity dimension key",
            )

            entities[code] = row

    counts = Counter(item["entity_type"] for item in entities.values())

    require(
        counts
        == {
            "individual_economy": 217,
            "aggregate": 49,
        },
        "Unexpected entity classification",
    )

    metadata = json.loads(indicators_file.read_text(encoding="utf-8"))

    require(
        set(metadata) == set(VARIABLES),
        "Indicator dimension mismatch",
    )

    with panel.open(encoding="utf-8", newline="") as stream:
        rows = build_panel(
            csv.DictReader(stream),
            entities,
            range(2000, 2024),
        )

    report = describe_panel(rows)

    require(
        report["rows"] == 5208
        and report["potential_cells"] == 20832
        and report["missing_cells"] == 4343,
        "Unexpected analytical coverage",
    )

    report.update(
        {
            "schema_version": "1.0",
            "pipeline_version": "0.1.0",
            "economies": 217,
            "excluded_aggregates": 49,
            "period": [2000, 2023],
            "input_hashes": {
                str(path.relative_to(project)): expected
                for path, expected in controls.items()
            },
            "pipeline_sha256": sha256(Path(__file__)),
            "lockfile_sha256": sha256(project / "uv.lock"),
            "missing_values_imputed": False,
            "incomplete_rows_removed": False,
            "flagged_values_removed": False,
            "ppp_metadata_review": {
                "indicator": "NY.GDP.PCAP.PP.KD",
                "operational_reference_year": 2021,
                "historical_title_reference_year": 2017,
                "status": "provisional_pending_verification",
                "values_rescaled": False,
            },
            "historical_income_groups_applied": False,
            "scientific_validation": "pending",
            "license_review": "pending",
        }
    )

    buffer = io.StringIO(newline="")

    writer = csv.DictWriter(
        buffer,
        fieldnames=[
            "entity_code",
            "entity_name",
            "year",
            *VARIABLES.values(),
        ],
        lineterminator="\n",
    )

    writer.writeheader()
    writer.writerows(rows)

    panel_raw = buffer.getvalue().encode("utf-8")

    for path, expected in controls.items():
        require(
            sha256(path) == expected,
            f"Input changed: {path.name}",
        )

    output = base / "wdi-analytical-v1"

    write_bundle(
        output,
        {
            "economy-year-panel.csv": panel_raw,
            "analytical-quality.json": json_bytes(report),
        },
    )

    print("Economies:", report["economies"])
    print("Economy-year rows:", report["rows"])
    print("Potential cells:", report["potential_cells"])
    print("Missing cells:", report["missing_cells"])
    print("Complete rows:", report["complete_rows"])
    print("Incomplete rows:", report["incomplete_rows"])
    print("Flagged values:", report["flagged_value_count"])

    print("\nMISSING BY VARIABLE")
    print(json.dumps(report["missing_by_variable"], indent=2))

    print("\nAVAILABILITY PATTERNS")
    print(json.dumps(report["availability_patterns"], indent=2))

    print("\nCOVERAGE BY YEAR")

    for year, counts in report["coverage_by_year"].items():
        print(
            year,
            "| rows:",
            counts["rows"],
            "| complete:",
            counts.get("complete_rows", 0),
            "| missing cells:",
            counts["missing_cells"],
        )

    print("\nSELECTED ECONOMIES")

    for code in (
        "BRA",
        "PRT",
        "ESP",
        "USA",
        "DEU",
        "FIN",
        "KOR",
        "CHN",
    ):
        if code in report["coverage_by_economy"]:
            print(
                code,
                json.dumps(report["coverage_by_economy"][code]),
            )

    print("\nVALUES REQUIRING REVIEW")
    print(json.dumps(report["flagged_values"][:30], indent=2))

    print("\nOutput SHA-256:")
    print(sha256(output / "economy-year-panel.csv"))
    print("RESULT: ANALYTICAL PANEL COMPLETED")


if __name__ == "__main__":
    main()
