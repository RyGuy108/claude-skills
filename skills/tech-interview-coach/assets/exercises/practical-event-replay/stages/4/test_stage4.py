import json
import unittest

from replayer import Replayer


def ev(**kw):
    return json.dumps(kw)


class Stage4(unittest.TestCase):
    def setUp(self):
        self.r = Replayer()
        self.r.load([ev(id="1", type="deposit", account="A", amount=100, ts=10),
                     ev(id="2", type="transfer", account="A", to="B", amount=30, ts=20),
                     ev(id="3", type="withdraw", account="B", amount=50, ts=25),
                     ev(id="4", type="withdraw", account="A", amount=5, ts=30)])

    def test_balance_at(self):
        self.assertEqual(self.r.balance_at("A", 5), 0)
        self.assertEqual(self.r.balance_at("A", 10), 100)
        self.assertEqual(self.r.balance_at("A", 20), 70)
        self.assertEqual(self.r.balance_at("B", 25), 30)
        self.assertEqual(self.r.balance_at("A", 99), 65)
        self.assertEqual(self.r.balance_at("Z", 99), 0)

    def test_statement(self):
        self.assertEqual(self.r.statement("A"), [(10, "1", 100, 100), (20, "2", -30, 70), (30, "4", -5, 65)])
        self.assertEqual(self.r.statement("B"), [(20, "2", 30, 30)])


if __name__ == "__main__":
    unittest.main()
