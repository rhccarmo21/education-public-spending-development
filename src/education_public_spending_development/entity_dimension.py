"""Build the World Bank entity dimension."""

import csv
import hashlib
import json
import tempfile
from collections import Counter
from datetime import UTC, datetime
from urllib.request import Request, urlopen

from .paths import get_project_root

API_URL = "https://api.worldbank.org/v2/country?format=json&per_page=400"

PANEL_SHA = "f61694209e86ac6f4ba9f5edac7d19ea20c4b3f32d341a52f31191a3b81eeadd"


def digest(raw):
    """Return the SHA-256 digest of bytes."""
    return hashlib.sha256(raw).hexdigest()


def classify_entity(metadata):
    """Distinguish individual economies and aggregates."""
    if metadata is None:
        return "unresolved"

    region = metadata.get("region") or {}
    code = str(region.get("id", "")).strip()
    name = str(region.get("value", "")).strip()

    if code == "NA" and name.casefold() == "aggregates":
        return "aggregate"

    if code not in {"", "NA"} and name and name.casefold() != "aggregates":
        return "individual_economy"

    return "unresolved"


def index_metadata(raw):
    """Validate and index a complete API response."""
    payload = json.loads(raw)

    if not isinstance(payload, list) or len(payload) != 2:
        raise ValueError("Unexpected API response")

    pagination, records = payload

    if (
        int(pagination["page"]) != 1
        or int(pagination["pages"]) != 1
        or int(pagination["total"]) != len(records)
    ):
        raise ValueError("Incomplete API response")

    index = {}

    for item in records:
        code = item["id"]

        if not code or code in index:
            raise ValueError("Invalid or duplicated API code")

        index[code] = item

    return index


def write_bundle(destination, files):
    """Publish a new version without replacing existing files."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)

    files = dict(files)

    files["SHA256SUMS"] = "".join(
        f"{digest(raw)}  {name}\n" for name, raw in sorted(files.items())
    ).encode()

    with tempfile.TemporaryDirectory(
        prefix=".entity-stage-",
        dir=destination.parent,
    ) as temporary:
        from pathlib import Path

        stage = Path(temporary) / "bundle"
        stage.mkdir()

        for name, raw in files.items():
            (stage / name).write_bytes(raw)

            if (stage / name).read_bytes() != raw:
                raise RuntimeError("Write verification failed")

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)

        stage.rename(destination)


def get_snapshot(destination):
    """Acquire metadata once and reuse the preserved response."""
    if destination.exists():
        raw = (destination / "country-api.json").read_bytes()

        provenance = json.loads((destination / "provenance.json").read_bytes())

        if provenance["sha256"] != digest(raw) or provenance["url"] != API_URL:
            raise ValueError("Metadata snapshot changed")

        print("Existing metadata snapshot reused")
        return raw, provenance

    request = Request(
        API_URL,
        headers={"Accept": "application/json"},
    )

    with urlopen(request, timeout=60) as response:
        raw = response.read(10_000_001)

        if len(raw) > 10_000_000:
            raise ValueError("API response exceeds size limit")

        final_url = response.geturl()

    index_metadata(raw)

    provenance = {
        "provider": "World Bank",
        "url": API_URL,
        "final_url": final_url,
        "retrieved_at_utc": datetime.now(UTC).isoformat(),
        "sha256": digest(raw),
        "historical_classification": False,
    }

    write_bundle(
        destination,
        {
            "country-api.json": raw,
            "provenance.json": (json.dumps(provenance, indent=2) + "\n").encode(),
        },
    )

    print("New metadata snapshot preserved")
    return raw, provenance


def main():
    """Create the entity dimension and classification report."""
    import io

    project = get_project_root()

    panel = project / "data/processed/wdi-panel-v1/wdi-panel.csv"

    panel_raw = panel.read_bytes()

    if digest(panel_raw) != PANEL_SHA:
        raise ValueError("Panel integrity check failed")

    entities = {}
    observations = Counter()
    missing = Counter()

    reader = csv.DictReader(io.StringIO(panel_raw.decode("utf-8")))

    for row in reader:
        code = row["entity_code"]
        name = row["entity_name"]

        if not code or not name:
            raise ValueError("Missing panel entity")

        if entities.setdefault(code, name) != name:
            raise ValueError("Inconsistent entity name")

        observations[code] += 1

        if row["value"] == "":
            missing[code] += 1

    if (
        len(entities) != 266
        or sum(observations.values()) != 25536
        or any(n != 96 for n in observations.values())
        or sum(missing.values()) != 4631
    ):
        raise ValueError("Unexpected panel structure")

    snapshot = project / "data/external/wb-entity-metadata-v1"

    output = project / "data/processed/wdi-entities-v1"

    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    raw, provenance = get_snapshot(snapshot)
    metadata = index_metadata(raw)

    counts = Counter()
    coverage = {}
    unresolved = []
    name_differences = []

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")

    writer.writerow(
        [
            "entity_code",
            "entity_name_wdi",
            "entity_name_api",
            "entity_type",
            "region_code",
            "region_name",
            "income_code",
            "income_name",
        ]
    )

    for code, name in sorted(entities.items()):
        item = metadata.get(code)
        kind = classify_entity(item)

        counts[kind] += 1

        item = item or {}
        region = item.get("region") or {}
        income = item.get("incomeLevel") or {}

        api_name = item.get("name", "")

        if kind == "unresolved":
            unresolved.append({"code": code, "name": name})

        if api_name and api_name.strip() != name.strip():
            name_differences.append(
                {
                    "code": code,
                    "wdi_name": name,
                    "api_name": api_name,
                }
            )

        group = coverage.setdefault(
            kind,
            {"observations": 0, "missing_values": 0},
        )

        group["observations"] += observations[code]
        group["missing_values"] += missing[code]

        writer.writerow(
            [
                code,
                name,
                api_name,
                kind,
                region.get("id", ""),
                region.get("value", ""),
                income.get("id", ""),
                income.get("value", ""),
            ]
        )

    dimension = buffer.getvalue().encode("utf-8")

    report = {
        "schema_version": "1.0",
        "panel_sha256": PANEL_SHA,
        "metadata_sha256": provenance["sha256"],
        "metadata_retrieved_at_utc": (provenance["retrieved_at_utc"]),
        "dimension_sha256": digest(dimension),
        "api_entities": len(metadata),
        "panel_entities": len(entities),
        "classification": dict(counts),
        "coverage_by_entity_type": coverage,
        "unresolved_entities": unresolved,
        "name_differences": name_differences,
        "api_codes_not_in_panel": sorted(set(metadata) - set(entities)),
        "historical_income_classification": False,
        "historical_region_classification": False,
        "source_license_review": "pending",
        "panel_modified": False,
    }

    write_bundle(
        output,
        {
            "dim-entity.csv": dimension,
            "classification-report.json": (
                json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
        },
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))

    if unresolved:
        print("CLASSIFICATION: REVIEW REQUIRED")
    else:
        print("CLASSIFICATION: COMPLETE")


if __name__ == "__main__":
    main()
