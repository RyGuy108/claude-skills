import json
import unittest

from replayer import Replayer


def ev(**kw):
    return json.dumps(kw)


class Stage1(unittest.TestCase):
    def test_deposits_and_withdrawals(self):
        r = Replayer()
        r.load([ev(id="1", type="deposit", account="A", amount=500, ts=1),
                ev(id="2", type="withdraw", account="A", amount=200, ts=2),
                ev(id="3", type="deposit", account="B", amount=50, ts=3)])
        self.assertEqual(r.balances(), {"A": 300, "B": 50})

    def test_malformed_lines_are_counted(self):
        r = Replayer()
        r.load(["not json",
                ev(id="1", type="deposit", account="A", amount=100, ts=1),
                ev(id="2", type="refund", account="A", amount=5, ts=2),
                ev(id="3", type="deposit", account="A", ts=3),
                ev(id="4", type="deposit", account="A", amount=-5, ts=4),
                "",
                "   "])
        self.assertEqual(r.balances(), {"A": 100})
        self.assertEqual(r.malformed_count(), 4)

    def test_load_twice_adds_up(self):
        r = Replayer()
        r.load([ev(id="1", type="deposit", account="A", amount=100, ts=1)])
        r.load([ev(id="2", type="deposit", account="A", amount=1, ts=2)])
        self.assertEqual(r.balances(), {"A": 101})

    def test_empty_log(self):
        r = Replayer()
        r.load([])
        self.assertEqual(r.balances(), {})
        self.assertEqual(r.malformed_count(), 0)


if __name__ == "__main__":
    unittest.main()
