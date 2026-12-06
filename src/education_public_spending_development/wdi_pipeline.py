"""Extract a reproducible longitudinal panel from WDI."""

import csv
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .paths import get_datasets_root, get_project_root

EXPECTED_SHA = "3cda0e5e40c52cc98346bd675be0d568ca377dda886819d0f1cf8eae7151f623"

SOURCE_PATH = "library/world-bank/wdi/legacy-20261205/raw/WDICSV.csv"

INDICATORS = (
    "SE.XPD.TOTL.GD.ZS",
    "SE.SEC.ENRR",
    "NY.GDP.PCAP.PP.KD",
    "NY.GDP.MKTP.KD.ZG",
)

COLUMNS = (
    "entity_code",
    "entity_name",
    "indicator_code",
    "indicator_name",
    "year",
    "value",
)

WDI_HEADER = [
    "Country Name",
    "Country Code",
    "Indicator Name",
    "Indicator Code",
]


def sha256(path):
    """Return the SHA-256 digest of a file."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalize_value(raw):
    """Preserve numeric precision and explicit missingness."""
    value = raw.strip()

    if value in {"", ".."}:
        return ""

    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f"Invalid numeric value: {value!r}") from error

    if not number.is_finite():
        raise ValueError(f"Non-finite numeric value: {value!r}")

    return value


def extract_panel(stream, indicators, start_year, end_year):
    """Convert selected WDI series to longitudinal records."""
    reader = csv.reader(stream, strict=True)

    header = None

    for _, row in zip(range(20), reader, strict=False):
        if row[:4] == WDI_HEADER:
            header = row
            break

    if header is None:
        raise ValueError("WDI header not found")

    years = list(range(start_year, end_year + 1))
    positions = {}

    for year in years:
        if header.count(str(year)) != 1:
            raise ValueError(f"Missing or duplicated year: {year}")

        positions[year] = header.index(str(year))

    selected = set(indicators)
    seen = set()
    result = []

    entity_names = {}
    indicator_names = {}

    for row in reader:
        if not row or not any(row):
            continue

        if len(row) < 4:
            raise ValueError("Malformed source row")

        name, code, indicator_name, indicator = (value.strip() for value in row[:4])

        if indicator not in selected:
            continue

        if not code or not name or not indicator_name:
            raise ValueError("Missing entity or indicator identity")

        if len(row) != len(header):
            raise ValueError(f"Unexpected row width: {code}/{indicator}")

        key = (code, indicator)

        if key in seen:
            raise ValueError(f"Duplicate source key: {key}")

        seen.add(key)

        previous_name = entity_names.setdefault(code, name)

        if previous_name != name:
            raise ValueError(f"Inconsistent entity name: {code}")

        previous_indicator_name = indicator_names.setdefault(indicator, indicator_name)

        if previous_indicator_name != indicator_name:
            raise ValueError(f"Inconsistent indicator name: {indicator}")

        for year in years:
            value = normalize_value(row[positions[year]])

            result.append(
                (
                    code,
                    name,
                    indicator,
                    indicator_name,
                    year,
                    value,
                )
            )

    found = {record[2] for record in result}

    if found != selected:
        raise ValueError("Requested indicators not found")

    return sorted(
        result,
        key=lambda record: (
            record[0],
            record[2],
            record[4],
        ),
    )


def summarize(records):
    """Describe coverage without imputing missing values."""
    totals = Counter()
    missing = Counter()
    entities = defaultdict(set)

    for code, _, indicator, _, _, value in records:
        totals[indicator] += 1
        entities[indicator].add(code)

        if value == "":
            missing[indicator] += 1

    return {
        indicator: {
            "entities": len(entities[indicator]),
            "observations": totals[indicator],
            "observed_values": (totals[indicator] - missing[indicator]),
            "missing_values": missing[indicator],
            "missing_percentage": round(
                100 * missing[indicator] / totals[indicator],
                4,
            ),
        }
        for indicator in sorted(totals)
    }


def main():
    """Execute the institutional WDI extraction pipeline."""
    project = get_project_root()
    datasets = get_datasets_root()

    config_path = project / "configs/sources.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    source_config = config["source"]
    selection = config["selection"]

    if (
        source_config["path"] != SOURCE_PATH
        or source_config["sha256"] != EXPECTED_SHA
        or tuple(selection["indicators"]) != INDICATORS
        or selection["start_year"] != 2000
        or selection["end_year"] != 2023
    ):
        raise RuntimeError("Source configuration changed")

    source = datasets / SOURCE_PATH

    if not source.is_file() or source.resolve() != source:
        raise RuntimeError("Invalid institutional source")

    output = project / "data/processed/wdi-panel-v1"

    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    print("Source:", source)
    print("Verifying source SHA-256...")

    if sha256(source) != EXPECTED_SHA:
        raise RuntimeError("Source integrity check failed")

    print("Source integrity: OK")

    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        records = extract_panel(stream, INDICATORS, 2000, 2023)

    entities = defaultdict(set)

    for record in records:
        entities[record[2]].add(record[0])

    reference = entities[INDICATORS[0]]

    if len(reference) != 266:
        raise RuntimeError("Unexpected entity count")

    if any(codes != reference for codes in entities.values()):
        raise RuntimeError("Inconsistent entity coverage")

    keys = {(record[0], record[2], record[4]) for record in records}

    expected = 266 * 4 * 24

    if len(records) != expected or len(keys) != expected:
        raise RuntimeError("Unexpected panel cardinality")

    coverage = summarize(records)

    quality = {
        "schema_version": "1.0",
        "pipeline_version": "0.1.0",
        "source": SOURCE_PATH,
        "source_sha256": EXPECTED_SHA,
        "config_sha256": sha256(config_path),
        "pipeline_sha256": sha256(Path(__file__)),
        "lockfile_sha256": sha256(project / "uv.lock"),
        "period": {"start": 2000, "end": 2023},
        "entities": len(reference),
        "indicators": len(INDICATORS),
        "observations": len(records),
        "duplicate_keys": len(records) - len(keys),
        "missing_values": sum(row["missing_values"] for row in coverage.values()),
        "coverage_by_indicator": coverage,
        "entity_classification": "pending",
        "contains_countries_and_aggregates": True,
        "missing_values_imputed": False,
        "numeric_precision": "source_text_preserved",
        "scientific_validation": "pending",
        "source_authentication": "pending",
        "license_review": "pending",
    }

    with tempfile.TemporaryDirectory(
        prefix=".wdi-stage-",
        dir=output.parent,
    ) as temporary:
        stage = Path(temporary) / "panel"
        stage.mkdir()

        panel = stage / "wdi-panel.csv"

        with panel.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            writer.writerows(records)

        quality["output_sha256"] = sha256(panel)

        report = stage / "quality.json"

        report.write_text(
            json.dumps(
                quality,
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        (stage / "SHA256SUMS").write_text(
            "".join(f"{sha256(path)}  {path.name}\n" for path in (report, panel)),
            encoding="utf-8",
        )

        if sha256(source) != EXPECTED_SHA:
            raise RuntimeError("Source changed during extraction")

        if output.exists() or output.is_symlink():
            raise FileExistsError(output)

        stage.rename(output)

    print("Output:", output)
    print(json.dumps(quality, indent=2))
    print("RESULT: WDI EXTRACTION COMPLETED")


if __name__ == "__main__":
    main()
