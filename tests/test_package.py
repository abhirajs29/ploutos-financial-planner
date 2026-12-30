"""Smoke test: proves pytest runs and can import the installed package."""

import ploutos


def test_package_imports_and_has_a_version() -> None:
    assert ploutos.__version__
