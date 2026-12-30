"""Tests for converting amounts to whole cents and back to text."""

from decimal import Decimal

import pytest

from ploutos.money import format_cents, to_cents


def test_the_shortcut_gets_these_amounts_wrong() -> None:
    """Shows the bug this module exists to prevent. It tests Python, not us.

    Multiplying by 100 and dropping the decimals is the obvious way to get
    cents. It loses a cent on some amounts and mishandles a half cent.
    """
    assert int(0.29 * 100) == 28
    assert int(19.99 * 100) == 1998
    assert round(1.005 * 100) == 100


@pytest.mark.parametrize(
    ("amount", "cents"),
    [(0.1, 10), (0.29, 29), (1.005, 101), (19.99, 1999), (-5.5, -550)],
)
def test_to_cents_gets_the_awkward_amounts_right(amount: float, cents: int) -> None:
    assert to_cents(amount) == cents


def test_to_cents_gives_a_whole_number() -> None:
    assert type(to_cents(19.99)) is int


def test_to_cents_takes_whole_dollars() -> None:
    assert to_cents(5) == 500
    assert to_cents(0) == 0


def test_to_cents_takes_an_exact_decimal() -> None:
    assert to_cents(Decimal("12.34")) == 1234


@pytest.mark.parametrize(
    ("amount", "cents"),
    [(0.004, 0), (0.005, 1), (-0.004, 0), (-0.005, -1), (-1.005, -101)],
)
def test_half_a_cent_rounds_away_from_zero(amount: float, cents: int) -> None:
    assert to_cents(amount) == cents


def test_to_cents_absorbs_the_noise_left_by_decimal_arithmetic() -> None:
    assert 0.1 + 0.2 != 0.3

    assert to_cents(0.1 + 0.2) == 30


def test_every_amount_up_to_a_hundred_dollars_survives_the_round_trip() -> None:
    for cents in range(-10_000, 10_001):
        assert to_cents(cents / 100) == cents


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), float("-inf")])
def test_to_cents_refuses_a_value_that_is_not_a_number(amount: float) -> None:
    with pytest.raises(ValueError, match="not an amount of money"):
        to_cents(amount)


@pytest.mark.parametrize(
    ("cents", "text"),
    [
        (0, "$0.00"),
        (5, "$0.05"),
        (1999, "$19.99"),
        (123456, "$1,234.56"),
        (100000000, "$1,000,000.00"),
        (-5, "-$0.05"),
        (-550, "-$5.50"),
    ],
)
def test_format_cents_writes_dollars_and_cents(cents: int, text: str) -> None:
    assert format_cents(cents) == text
