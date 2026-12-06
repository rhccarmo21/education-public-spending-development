"""Basic package import test."""

from importlib import import_module


def test_package_import():
    """Verify that the project package can be imported."""
    module = import_module("education_public_spending_development")
    assert module.__name__ == "education_public_spending_development"
