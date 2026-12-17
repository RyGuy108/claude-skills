from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def to_cents(amount: Decimal) -> Decimal:
    """Round a dollar amount to cents, halves rounding up (store policy)."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def sales_tax(taxable_subtotal: Decimal, rate: Decimal) -> Decimal:
    """Tax owed on the taxable part of an order, rounded to cents."""
    return Decimal(str(round(float(taxable_subtotal * rate), 2)))
