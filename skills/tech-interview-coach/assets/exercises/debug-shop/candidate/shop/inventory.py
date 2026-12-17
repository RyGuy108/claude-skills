import logging

log = logging.getLogger(__name__)


class OutOfStock(Exception):
    pass


class Inventory:
    def __init__(self, stock):
        self._stock = dict(stock)
        self._reserved = {}

    def available(self, sku):
        return self._stock.get(sku, 0) - self._reserved.get(sku, 0)

    def reserve(self, cart):
        """Reserve every line of a cart, all or nothing."""
        short = [sku for sku, qty in cart.items if self.available(sku) < qty]
        if short:
            log.warning("reservation failed for %s", short)
            raise OutOfStock(", ".join(short))
        for sku, qty in cart.items:
            self._reserved[sku] = self._reserved.get(sku, 0) + qty

    def release(self, cart):
        for sku, qty in cart.items:
            self._reserved[sku] = max(0, self._reserved.get(sku, 0) - qty)
