"""Comparative descriptive analysis of WDI indicators."""

import json
from collections import defaultdict
from html import escape
from itertools import combinations
from pathlib import Path
from statistics import StatisticsError, correlation, mean

from .entity_dimension import write_bundle
from .exploratory_analysis import (
    EXPECTED_SHA,
    FIELDS,
    csv_bytes,
    fixed_cohort,
    numeric_median,
    read_rows,
    select_rows,
)
from .paths import get_project_root
from .reference_dimensions import json_bytes, require
from .wdi_pipeline import sha256

LABELS = {
    FIELDS[0]: "Government education expenditure (% of GDP)",
    FIELDS[1]: "Secondary school enrollment (gross %)",
    FIELDS[2]: "GDP per capita, PPP (2021 reference provisional)",
    FIELDS[3]: "GDP growth (annual %)",
}

COUNTRIES = {
    "BRA": "Brazil",
    "PRT": "Portugal",
    "ESP": "Spain",
    "DEU": "Germany",
    "FIN": "Finland",
    "USA": "United States",
    "KOR": "South Korea",
}

MAIN_CODES = tuple(COUNTRIES)[:5]
EXTENDED_CODES = tuple(COUNTRIES)

COLORS = (
    "#16804b",
    "#245da8",
    "#c77716",
    "#333333",
    "#8054b3",
    "#bb3945",
    "#188b92",
)


def matched_sample(rows, codes, start, end):
    """Select and validate a complete comparative sample."""
    selected = [
        row
        for row in rows
        if row["entity_code"] in codes and start <= int(row["year"]) <= end
    ]

    expected = {(code, year) for code in codes for year in range(start, end + 1)}

    keys = {(row["entity_code"], int(row["year"])) for row in selected}

    require(
        keys == expected and len(selected) == len(keys),
        "Incomplete comparative grid",
    )

    require(
        len(select_rows(selected, FIELDS)) == len(selected),
        "Missing comparative observation",
    )

    return sorted(
        selected,
        key=lambda row: (row["entity_code"], int(row["year"])),
    )


def safe_correlation(x, y):
    """Calculate Pearson r when mathematically defined."""
    if len(x) < 2:
        return None

    try:
        return round(correlation(x, y), 8)
    except StatisticsError:
        return None


def association(rows, x_field, y_field):
    """Compare pooled and within-economy associations."""
    eligible = select_rows(rows, (x_field, y_field))

    groups = defaultdict(list)

    for row in eligible:
        groups[row["entity_code"]].append((float(row[x_field]), float(row[y_field])))

    x = [float(row[x_field]) for row in eligible]
    y = [float(row[y_field]) for row in eligible]

    within_x = []
    within_y = []
    within_groups = 0

    for values in groups.values():
        if len(values) < 2:
            continue

        within_groups += 1

        group_x, group_y = zip(*values, strict=True)

        mx = mean(group_x)
        my = mean(group_y)

        within_x.extend(value - mx for value in group_x)
        within_y.extend(value - my for value in group_y)

    return {
        "variable_x": x_field,
        "variable_y": y_field,
        "pooled_observations": len(eligible),
        "pooled_economies": len(groups),
        "pooled_pearson_r": safe_correlation(x, y),
        "within_observations": len(within_x),
        "within_economies": within_groups,
        "within_pearson_r": safe_correlation(within_x, within_y),
    }


def line_chart(rows, field, codes, start, end):
    """Render a standalone SVG for complete annual series."""
    width = 960
    height = 540
    left = 105
    right = 910
    top = 90
    bottom = 410

    values = [float(row[field]) for row in rows]

    low = min(values)
    high = max(values)

    padding = (high - low) * 0.08 or 1.0
    low -= padding
    high += padding

    def px(year):
        return left + ((year - start) / (end - start)) * (right - left)

    def py(value):
        return bottom - ((value - low) / (high - low)) * (bottom - top)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" fill="#202020">',
        '<text x="40" y="35" font-size="23" '
        'font-weight="bold">'
        f"{escape(LABELS[field])}</text>",
        f'<text x="40" y="59" font-size="13">Selected economies | {start}-{end}</text>',
    ]

    for index in range(6):
        value = low + (high - low) * index / 5
        ypos = py(value)

        parts.append(
            f'<line x1="{left}" y1="{ypos:.2f}" '
            f'x2="{right}" y2="{ypos:.2f}" '
            'stroke="#dddddd"/>'
        )

        parts.append(
            f'<text x="{left - 12}" y="{ypos + 4:.2f}" '
            'text-anchor="end" font-size="12">'
            f"{value:,.1f}</text>"
        )

    for year in range(start, end + 1):
        xpos = px(year)

        parts.append(
            f'<text x="{xpos:.2f}" y="{bottom + 25}" '
            'text-anchor="middle" font-size="12">'
            f"{year}</text>"
        )

    for index, code in enumerate(codes):
        color = COLORS[index]

        series = sorted(
            (row for row in rows if row["entity_code"] == code),
            key=lambda row: int(row["year"]),
        )

        points = " ".join(
            f"{px(int(row['year'])):.2f},{py(float(row[field])):.2f}" for row in series
        )

        parts.append(
            f'<polyline points="{points}" '
            f'stroke="{color}" stroke-width="2.5" '
            'fill="none"/>'
        )

        for row in series:
            xpos = px(int(row["year"]))
            ypos = py(float(row[field]))

            parts.append(
                f'<circle cx="{xpos:.2f}" cy="{ypos:.2f}" r="3" fill="{color}"/>'
            )

        lx = 45 + (index % 4) * 225
        ly = 462 + (index // 4) * 23

        parts.append(
            f'<line x1="{lx}" y1="{ly - 4}" '
            f'x2="{lx + 25}" y2="{ly - 4}" '
            f'stroke="{color}" stroke-width="3"/>'
        )

        parts.append(
            f'<text x="{lx + 32}" y="{ly}" '
            'font-size="13">'
            f"{escape(COUNTRIES[code])}</text>"
        )

    parts.append(
        '<text x="40" y="520" font-size="11">'
        "Source: World Bank WDI, institutional legacy snapshot. "
        "Exploratory results.</text>"
    )

    parts.append("</g></svg>\n")

    return "".join(parts).encode("utf-8")


def main():
    """Generate comparative research products."""
    project = get_project_root()

    source = project / "data/processed/wdi-analytical-v1" / "economy-year-panel.csv"

    require(
        sha256(source) == EXPECTED_SHA,
        "Analytical source changed",
    )

    rows = read_rows(source)

    require(len(rows) == 5208, "Unexpected panel size")

    main_sample = matched_sample(rows, MAIN_CODES, 2012, 2021)

    extended_sample = matched_sample(rows, EXTENDED_CODES, 2015, 2021)

    window = [row for row in rows if 2010 <= int(row["year"]) <= 2021]

    cohort = fixed_cohort(window, FIELDS, range(2010, 2022))

    require(len(cohort) == 58, "Cohort size changed")

    balanced = matched_sample(window, cohort, 2010, 2021)

    require(len(balanced) == 696, "Balanced sample size")

    associations = []

    for scope, sample in (
        ("available_pairs", window),
        ("balanced_four_indicators", balanced),
    ):
        for x_field, y_field in combinations(FIELDS, 2):
            associations.append(
                {
                    "sample": scope,
                    **association(sample, x_field, y_field),
                }
            )

    medians = []

    for year in range(2010, 2022):
        available = [row for row in window if int(row["year"]) == year]

        fixed = [row for row in balanced if int(row["year"]) == year]

        for field in FIELDS:
            medians.append(
                {
                    "year": year,
                    "variable": field,
                    "available_economies": len(select_rows(available, (field,))),
                    "available_median": numeric_median(available, field),
                    "fixed_economies": len(fixed),
                    "fixed_median": numeric_median(fixed, field),
                }
            )

    report = {
        "schema_version": "1.0",
        "analytical_panel_sha256": EXPECTED_SHA,
        "pipeline_sha256": sha256(Path(__file__)),
        "lockfile_sha256": sha256(project / "uv.lock"),
        "main_sample": {
            "period": [2012, 2021],
            "codes": MAIN_CODES,
            "rows": len(main_sample),
        },
        "extended_sample": {
            "period": [2015, 2021],
            "codes": EXTENDED_CODES,
            "rows": len(extended_sample),
        },
        "balanced_cohort": {
            "period": [2010, 2021],
            "codes": sorted(cohort),
            "economies": len(cohort),
            "rows": len(balanced),
        },
        "associations": len(associations),
        "annual_medians": len(medians),
        "selection": "exploratory_nonrepresentative",
        "causal_inference": False,
        "time_effects_controlled": False,
        "population_weighting_applied": False,
        "missing_values_imputed": False,
        "ppp_reference_status": "provisional",
        "publication_approval": False,
    }

    files = {
        "main-comparison.csv": csv_bytes(main_sample),
        "extended-comparison.csv": csv_bytes(extended_sample),
        "balanced-cohort.csv": csv_bytes(balanced),
        "annual-cohort-medians.csv": csv_bytes(medians),
        "correlations.csv": csv_bytes(associations),
        "comparison-report.json": json_bytes(report),
    }

    for field in FIELDS:
        files[f"{field}.svg"] = line_chart(main_sample, field, MAIN_CODES, 2012, 2021)

    require(
        sha256(source) == EXPECTED_SHA,
        "Source changed during analysis",
    )

    output = project / "reports/outputs/wdi-comparative-v1"

    write_bundle(output, files)

    print(json.dumps(report, indent=2))

    print("\nASSOCIATIONS")

    for record in associations:
        print(json.dumps(record))

    print("\nSELECTED ECONOMIES - FIRST AND LAST YEARS")

    for row in main_sample:
        if int(row["year"]) in {2012, 2021}:
            print(json.dumps(row))

    print("\nOutput:", output)
    print("RESULT: COMPARATIVE ANALYSIS COMPLETED")


if __name__ == "__main__":
    main()
