"""Rebuild account balances from a log of JSON events. See spec_stage*.md."""


class Replayer:
    def load(self, lines):
        """Read an iterable of strings, one JSON event per line."""
        raise NotImplementedError

    def balances(self):
        """Return {account: balance} as ints (cents)."""
        raise NotImplementedError
