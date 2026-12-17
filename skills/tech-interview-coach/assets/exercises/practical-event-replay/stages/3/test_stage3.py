import json
import unittest

from replayer import Replayer


def ev(**kw):
    return json.dumps(kw)


class Stage3(unittest.TestCase):
    def test_overdraft_rejected(self):
        r = Replayer()
        r.load([ev(id="1", type="deposit", account="A", amount=50, ts=1),
                ev(id="2", type="withdraw", account="A", amount=80, ts=2),
                ev(id="3", type="withdraw", account="A", amount=50, ts=3)])
        self.assertEqual(r.balances(), {"A": 0})
        self.assertEqual(r.rejected(), [("2", "insufficient_funds")])

    def test_transfer(self):
        r = Replayer()
        r.load([ev(id="1", type="deposit", account="A", amount=100, ts=1),
                ev(id="2", type="transfer", account="A", to="B", amount=40, ts=2),
                ev(id="3", type="transfer", account="B", to="A", amount=41, ts=3)])
        self.assertEqual(r.balances(), {"A": 60, "B": 40})
        self.assertEqual(r.rejected(), [("3", "insufficient_funds")])

    def test_bad_transfers_are_malformed(self):
        r = Replayer()
        r.load([ev(id="1", type="transfer", account="A", amount=1, ts=1),
                ev(id="2", type="transfer", account="A", to="A", amount=1, ts=2)])
        self.assertEqual(r.malformed_count(), 2)

    def test_late_deposit_fixes_an_earlier_rejection(self):
        r = Replayer()
        r.load([ev(id="w", type="withdraw", account="A", amount=70, ts=5)])
        self.assertEqual(r.rejected(), [("w", "insufficient_funds")])
        r.load([ev(id="d", type="deposit", account="A", amount=100, ts=1)])
        self.assertEqual(r.balances(), {"A": 30})
        self.assertEqual(r.rejected(), [])

    def test_ties_break_by_id(self):
        r = Replayer()
        r.load([ev(id="b", type="withdraw", account="A", amount=10, ts=2),
                ev(id="a", type="deposit", account="A", amount=10, ts=2)])
        self.assertEqual(r.balances(), {"A": 0})
        self.assertEqual(r.rejected(), [])


if __name__ == "__main__":
    unittest.main()
