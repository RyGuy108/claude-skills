import unittest
from decimal import Decimal

from shop.cart import Cart
from shop.catalog import Catalog
from shop.inventory import Inventory, OutOfStock
from shop.pricing import line_total
from shop.tax import sales_tax, to_cents

CATALOG = Catalog.from_rows([
    {"sku": "PEN", "name": "Gel pen", "price": "1.25"},
    {"sku": "NB", "name": "Notebook", "price": "4.10"},
    {"sku": "BOOK", "name": "Textbook", "price": "89.99", "taxable": False},
])
RATE = Decimal("0.0825")


class PricingTests(unittest.TestCase):
    def test_no_discount_below_threshold(self):
        self.assertEqual(line_total(Decimal("1.25"), 9), Decimal("11.25"))

    def test_bulk_discount_at_threshold(self):
        # Ten or more of one item gets 10% off.
        self.assertEqual(line_total(Decimal("1.25"), 10), Decimal("11.25"))

    def test_bulk_discount_above_threshold(self):
        self.assertEqual(line_total(Decimal("2.00"), 20), Decimal("36.00"))

    def test_rejects_zero_quantity(self):
        with self.assertRaises(ValueError):
            line_total(Decimal("1.00"), 0)


class TaxTests(unittest.TestCase):
    def test_to_cents_rounds_half_up(self):
        self.assertEqual(to_cents(Decimal("2.345")), Decimal("2.35"))

    def test_tax_rounds_half_up(self):
        # 1.50 * 0.0825 = 0.12375 -> 0.12; 10.00 * 0.0825 = 0.825 -> 0.83
        self.assertEqual(sales_tax(Decimal("1.50"), RATE), Decimal("0.12"))
        self.assertEqual(sales_tax(Decimal("10.00"), RATE), Decimal("0.83"))

    def test_tax_on_large_order(self):
        self.assertEqual(sales_tax(Decimal("1234.50"), RATE), Decimal("101.85"))


class CartTests(unittest.TestCase):
    def test_add_merges_lines(self):
        cart = Cart(CATALOG)
        cart.add("PEN", 2)
        cart.add("PEN", 3)
        self.assertEqual(cart.items, [["PEN", 5]])

    def test_new_carts_start_empty(self):
        first = Cart(CATALOG)
        first.add("NB")
        second = Cart(CATALOG)
        self.assertEqual(second.items, [])

    def test_unknown_sku(self):
        with self.assertRaises(KeyError):
            Cart(CATALOG).add("NOPE")

    def test_textbook_is_not_taxed(self):
        cart = Cart(CATALOG)
        cart.add("BOOK")
        cart.add("NB", 2)
        self.assertEqual(cart.subtotal(), Decimal("98.19"))
        self.assertEqual(cart.taxable_subtotal(), Decimal("8.20"))
        self.assertEqual(cart.total(RATE), Decimal("98.87"))

    def test_bulk_order_total(self):
        cart = Cart(CATALOG)
        cart.add("PEN", 10)
        self.assertEqual(cart.total(RATE), Decimal("12.18"))


class InventoryTests(unittest.TestCase):
    def test_reserve_all_or_nothing(self):
        inv = Inventory({"PEN": 5, "NB": 1})
        cart = Cart(CATALOG)
        cart.add("PEN", 2)
        cart.add("NB", 2)
        with self.assertRaises(OutOfStock):
            inv.reserve(cart)
        self.assertEqual(inv.available("PEN"), 5)

    def test_reserve_and_release(self):
        inv = Inventory({"PEN": 5})
        cart = Cart(CATALOG)
        cart.add("PEN", 5)
        inv.reserve(cart)
        self.assertEqual(inv.available("PEN"), 0)
        inv.release(cart)
        self.assertEqual(inv.available("PEN"), 5)


if __name__ == "__main__":
    unittest.main()
