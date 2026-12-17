from decimal import Decimal

BULK_THRESHOLD = 10          # buying this many or more of one item gets the bulk rate
BULK_DISCOUNT = Decimal("0.10")


def line_total(unit_price: Decimal, qty: int) -> Decimal:
    """Price for one cart line, with the bulk discount applied when it qualifies."""
    if qty <= 0:
        raise ValueError("quantity must be positive")
    total = unit_price * qty
    if qty > BULK_THRESHOLD:
        total -= total * BULK_DISCOUNT
    return total
