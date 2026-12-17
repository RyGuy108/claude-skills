import json
import unittest

from replayer import Replayer


def ev(**kw):
    return json.dumps(kw)


class Stage2(unittest.TestCase):
    def test_duplicate_ids_apply_once(self):
        r = Replayer()
        line = ev(id="x", type="deposit", account="A", amount=100, ts=1)
        r.load([line, line])
        r.load([line])
        self.assertEqual(r.balances(), {"A": 100})
        self.assertEqual(r.malformed_count(), 0)

    def test_out_of_order_is_fine_for_totals(self):
        r = Replayer()
        r.load([ev(id="2", type="withdraw", account="A", amount=30, ts=5),
                ev(id="1", type="deposit", account="A", amount=100, ts=1)])
        self.assertEqual(r.balances(), {"A": 70})


if __name__ == "__main__":
    unittest.main()
