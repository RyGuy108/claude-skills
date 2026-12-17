from decimal import Decimal

from .pricing import line_total
from .tax import sales_tax, to_cents


class Cart:
    def __init__(self, catalog, items=[]):
        self.catalog = catalog
        self.items = items  # list of [sku, qty]

    def add(self, sku, qty=1):
        self.catalog.get(sku)  # fail fast on unknown sku
        for line in self.items:
            if line[0] == sku:
                line[1] += qty
                return
        self.items.append([sku, qty])

    def remove(self, sku):
        self.items = [line for line in self.items if line[0] != sku]

    def subtotal(self):
        return to_cents(sum((self._line(sku, qty) for sku, qty in self.items), Decimal("0")))

    def taxable_subtotal(self):
        return to_cents(sum((self._line(sku, qty) for sku, qty in self.items
                             if self.catalog.get(sku).taxable), Decimal("0")))

    def total(self, tax_rate):
        return self.subtotal() + sales_tax(self.taxable_subtotal(), tax_rate)

    def _line(self, sku, qty):
        return line_total(self.catalog.get(sku).price, qty)
