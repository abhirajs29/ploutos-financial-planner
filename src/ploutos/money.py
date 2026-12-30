"""Money as whole cents.

Every amount in this app is an integer number of cents. An integer is exact:
1999 plus 1 is 2000, every time. A number with a decimal point is not. Python
cannot store 19.99 exactly, so it stores the nearest value it can, which is a
hair under 19.99, and the gap shows up as soon as you do arithmetic with it.

Plaid sends amounts as decimal numbers such as 19.99. to_cents() converts one
to cents once, as it arrives. From there on the app only adds and subtracts
whole numbers. format_cents() turns cents back into text for a person to read.
"""

from decimal import ROUND_HALF_UP, Decimal


def to_cents(amount: float | int | Decimal) -> int:
    """Convert an amount in dollars to a whole number of cents.

    The amount is read through its text form, so 19.99 becomes the exact
    decimal 19.99 and not the slightly smaller value Python stores for it.
    Half a cent rounds away from zero: 1.005 gives 101 and -1.005 gives -101.
    """
    exact = Decimal(str(amount))
    if not exact.is_finite():
        raise ValueError(f"{amount!r} is not an amount of money")
    return int((exact * 100).to_integral_value(rounding=ROUND_HALF_UP))


def format_cents(cents: int) -> str:
    """Write cents as dollars for a person to read: 123456 gives $1,234.56."""
    # The sign is set aside first. Python's division rounds down, so dividing
    # -550 by 100 directly would give -6 dollars and 50 cents.
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}${dollars:,}.{remainder:02d}"
