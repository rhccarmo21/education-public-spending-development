"""Project and institutional dataset paths."""

import os
from pathlib import Path


def get_project_root() -> Path:
    """Return the project root in a source checkout."""
    root = Path(__file__).resolve().parents[2]

    if not (root / "pyproject.toml").is_file():
        raise RuntimeError("Project root could not be identified.")

    return root


def get_datasets_root() -> Path:
    """Return the configured institutional datasets directory."""
    value = os.environ.get("DATASETS_ROOT", "").strip()

    if not value:
        raise RuntimeError("DATASETS_ROOT is not configured.")

    path = Path(value).expanduser()

    if not path.is_absolute():
        raise ValueError("DATASETS_ROOT must be an absolute path.")

    if not path.is_dir():
        raise NotADirectoryError(path)

    return path.resolve()


def get_data_root() -> Path:
    """Return the project data directory."""
    return get_project_root() / "data"


def get_reports_root() -> Path:
    """Return the project reports directory."""
    return get_project_root() / "reports"


def get_models_root() -> Path:
    """Return the project models directory."""
    return get_project_root() / "models"
