"""Build versioned reference dimensions from WDI metadata."""

import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from .entity_dimension import digest, write_bundle
from .paths import get_datasets_root, get_project_root
from .wdi_pipeline import INDICATORS, sha256

PANEL_SHA = "f61694209e86ac6f4ba9f5edac7d19ea20c4b3f32d341a52f31191a3b81eeadd"

ENTITY_SHA = "43dfe3c3e823a72e8a0f4300e0059e3dbeb0e68a394beb21d956225bc77126b2"

CATALOG_SHA = "13d1f7ec66e414415f83fa29a926341e9d3404381e808aee7475eb375b72d2d2"


def require(condition, message):
    """Stop on a violated data contract."""
    if not condition:
        raise ValueError(message)


def revise_entities(rows, overrides):
    """Apply explicit, documented classification overrides."""
    result = []
    seen = set()
    applied = set()

    for source in rows:
        row = dict(source)
        code = row["entity_code"]

        require(
            bool(code) and code not in seen,
            "Invalid entity key",
        )

        seen.add(code)

        row["classification_basis"] = "world_bank_api"

        if code in overrides:
            rule = overrides[code]

            require(
                row["entity_name_wdi"] == rule["expected_name"]
                and row["entity_type"] == rule["previous_type"],
                "Override precondition failed",
            )

            require(
                rule["entity_type"] == "aggregate",
                "Unsupported override",
            )

            row["entity_type"] = rule["entity_type"]
            row["classification_basis"] = "documented_metadata_override"

            applied.add(code)

        require(
            row["entity_type"]
            in {
                "individual_economy",
                "aggregate",
            },
            "Unresolved entity remains",
        )

        result.append(row)

    require(
        applied == set(overrides),
        "Override not applied",
    )

    return sorted(result, key=lambda row: row["entity_code"])


def read_series(raw, indicators):
    """Extract original metadata for the requested series."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))

    fields = reader.fieldnames or []

    named = [field for field in fields if field.strip()]

    require(
        len(named) == len(set(named)),
        "Duplicate metadata columns",
    )

    require(
        {"Series Code", "Indicator Name"} <= set(named),
        "Unexpected metadata schema",
    )

    requested = set(indicators)
    result = {}

    for row in reader:
        code = (row.get("Series Code") or "").strip()

        if code not in requested:
            continue

        require(
            code not in result,
            f"Duplicate metadata series: {code}",
        )

        require(
            None not in row,
            f"Unexpected metadata width: {code}",
        )

        require(
            bool((row.get("Indicator Name") or "").strip()),
            f"Missing indicator name: {code}",
        )

        result[code] = {field: row.get(field) for field in named}

    require(
        set(result) == requested,
        "Incomplete indicator metadata",
    )

    return result


def json_bytes(value):
    """Encode deterministic JSON."""
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def main():
    """Create reference dimensions without altering inputs."""
    project = get_project_root()
    datasets = get_datasets_root()

    base = project / "data/processed"

    panel = base / "wdi-panel-v1/wdi-panel.csv"
    previous = base / "wdi-entities-v1/dim-entity.csv"

    output = base / "wdi-reference-v1"

    require(
        not output.exists() and not output.is_symlink(),
        "Output already exists",
    )

    panel_raw = panel.read_bytes()
    entity_raw = previous.read_bytes()

    require(
        digest(panel_raw) == PANEL_SHA,
        "Panel integrity failed",
    )

    require(
        digest(entity_raw) == ENTITY_SHA,
        "Entity dimension integrity failed",
    )

    override_path = project / "configs/entity-overrides.json"

    override_raw = override_path.read_bytes()
    overrides = json.loads(override_raw)["overrides"]

    reader = csv.DictReader(io.StringIO(entity_raw.decode("utf-8")))

    original_fields = list(reader.fieldnames or [])

    rows = revise_entities(list(reader), overrides)

    counts = Counter(row["entity_type"] for row in rows)

    require(
        dict(counts)
        == {
            "individual_economy": 217,
            "aggregate": 49,
        },
        "Unexpected classification counts",
    )

    entity_index = {row["entity_code"]: row for row in rows}

    entity_buffer = io.StringIO(newline="")

    writer = csv.DictWriter(
        entity_buffer,
        fieldnames=[
            *original_fields,
            "classification_basis",
        ],
        lineterminator="\n",
    )

    writer.writeheader()
    writer.writerows(rows)

    revised = entity_buffer.getvalue().encode("utf-8")

    print("Classificacao revisada:", dict(counts))
    print("FCS: agregado confirmado")

    collection = datasets / "library/world-bank/wdi/legacy-20261205"

    series = collection / "metadata/WDISeries.csv"

    require(
        series.is_file() and series.resolve() == series,
        "Invalid series metadata path",
    )

    expected = []

    for line in (collection / "SHA256SUMS").read_text().splitlines():
        if not line.strip():
            continue

        sha, name = line.split(maxsplit=1)

        if Path(name.lstrip("*")) == Path("metadata/WDISeries.csv"):
            expected.append(sha)

    require(
        len(expected) == 1,
        "Metadata checksum missing or ambiguous",
    )

    catalog = datasets / "catalog/lac-v0.2/catalogo.jsonl"

    require(
        sha256(catalog) == CATALOG_SHA,
        "Catalog integrity failed",
    )

    matches = [
        record
        for line in catalog.read_text().splitlines()
        if line.strip()
        for record in [json.loads(line)]
        if record["sha256"] == expected[0]
    ]

    require(
        len(matches) == 1,
        "Metadata not identified in catalog",
    )

    series_raw = series.read_bytes()

    require(
        digest(series_raw) == expected[0] and len(series_raw) == matches[0]["bytes"],
        "Metadata integrity failed",
    )

    metadata = read_series(series_raw, INDICATORS)

    print("WDISeries.csv: integridade confirmada")

    panel_names = defaultdict(set)
    coverage = defaultdict(Counter)
    keys = set()
    panel_entities = set()

    for row in csv.DictReader(io.StringIO(panel_raw.decode("utf-8"))):
        code = row["entity_code"]
        indicator = row["indicator_code"]
        year = int(row["year"])

        require(
            code in entity_index and indicator in metadata and 2000 <= year <= 2023,
            "Unmatched panel reference",
        )

        key = (code, indicator, year)

        require(
            key not in keys,
            "Duplicate observation",
        )

        keys.add(key)
        panel_entities.add(code)

        panel_names[indicator].add(row["indicator_name"])

        kind = entity_index[code]["entity_type"]

        coverage[kind]["observations"] += 1

        if row["value"] == "":
            coverage[kind]["missing"] += 1
        else:
            coverage[kind]["observed"] += 1

    require(
        len(keys) == 25536 and panel_entities == set(entity_index),
        "Panel coverage mismatch",
    )

    require(
        coverage["individual_economy"]["observations"] == 20832
        and coverage["individual_economy"]["missing"] == 4343
        and coverage["aggregate"]["observations"] == 4704
        and coverage["aggregate"]["missing"] == 288,
        "Unexpected coverage after classification",
    )

    dictionary = {}
    name_differences = []

    for code in sorted(metadata):
        item = metadata[code]

        require(
            len(panel_names[code]) == 1,
            "Inconsistent indicator naming",
        )

        panel_name = next(iter(panel_names[code]))

        if panel_name != item["Indicator Name"].strip():
            name_differences.append(
                {
                    "code": code,
                    "panel_name": panel_name,
                    "metadata_name": item["Indicator Name"],
                }
            )

        dictionary[code] = {
            "indicator_code": code,
            "panel_name": panel_name,
            "original_metadata": item,
        }

    dictionary_raw = json_bytes(dictionary)

    report = {
        "schema_version": "1.0",
        "panel_sha256": PANEL_SHA,
        "previous_entity_dimension_sha256": ENTITY_SHA,
        "revised_entity_dimension_sha256": digest(revised),
        "indicator_dimension_sha256": digest(dictionary_raw),
        "override_config_sha256": digest(override_raw),
        "pipeline_sha256": sha256(Path(__file__)),
        "series_metadata_path": str(series.relative_to(datasets)),
        "series_metadata_sha256": expected[0],
        "entities": dict(counts),
        "indicators": sorted(dictionary),
        "coverage": {kind: dict(values) for kind, values in coverage.items()},
        "indicator_name_differences": name_differences,
        "historical_income_classification": False,
        "historical_group_membership_inferred": False,
        "scientific_validation": "pending",
        "license_review": "pending",
    }

    write_bundle(
        output,
        {
            "dim-entity.csv": revised,
            "dim-indicator.json": dictionary_raw,
            "reference-report.json": json_bytes(report),
        },
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))

    print("\nMETADADOS DOS INDICADORES")

    for code, record in dictionary.items():
        print("\nINDICATOR:", code)

        for field, value in record["original_metadata"].items():
            if value:
                print(f"{field}: {value}")

    print("\nRESULT: REFERENCE DIMENSIONS COMPLETED")


if __name__ == "__main__":
    main()
