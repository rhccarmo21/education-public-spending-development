"""Tests for project and institutional dataset paths."""

from pathlib import Path

import pytest

from education_public_spending_development.paths import (
    get_data_root,
    get_datasets_root,
    get_models_root,
    get_project_root,
    get_reports_root,
)


def test_project_root():
    expected = Path(__file__).resolve().parents[1]
    assert get_project_root() == expected


def test_data_root():
    assert get_data_root() == get_project_root() / "data"


def test_reports_root():
    assert get_reports_root() == get_project_root() / "reports"


def test_models_root():
    assert get_models_root() == get_project_root() / "models"


def test_datasets_root_valid(monkeypatch, tmp_path):
    monkeypatch.setenv("DATASETS_ROOT", str(tmp_path))
    assert get_datasets_root() == tmp_path.resolve()


def test_datasets_root_missing(monkeypatch):
    monkeypatch.delenv("DATASETS_ROOT", raising=False)

    with pytest.raises(RuntimeError):
        get_datasets_root()


def test_datasets_root_relative(monkeypatch):
    monkeypatch.setenv("DATASETS_ROOT", "datasets")

    with pytest.raises(ValueError):
        get_datasets_root()


def test_datasets_root_nonexistent(monkeypatch, tmp_path):
    monkeypatch.setenv("DATASETS_ROOT", str(tmp_path / "missing"))

    with pytest.raises(NotADirectoryError):
        get_datasets_root()
