from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price: Decimal  # unit price in dollars
    taxable: bool = True


class Catalog:
    def __init__(self, products):
        self._by_sku = {p.sku: p for p in products}

    def get(self, sku):
        try:
            return self._by_sku[sku]
        except KeyError:
            raise KeyError(f"unknown sku {sku}") from None

    @classmethod
    def from_rows(cls, rows):
        """rows: iterable of dicts with sku, name, price (str) and optional taxable."""
        return cls(
            Product(r["sku"], r["name"], Decimal(r["price"]), r.get("taxable", True))
            for r in rows
        )
