"""Ploutos: a personal finance tracker built on the Plaid API."""

from importlib.metadata import version

# The version is written once, in pyproject.toml. This reads it back from the
# installed package, so the two can never disagree.
__version__ = version("ploutos")
