import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import support  # noqa: F401  (puts scripts/ on sys.path)
import review_queue as rq

DAY = date(2026, 12, 12)


class ReviewQueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "review.json"
        self.q = rq.Queue(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_card_is_due_tomorrow(self):
        card = self.q.add("Two pointers: container with most water", "coding", DAY)
        self.assertEqual(card.box, 1)
        self.assertEqual(card.due, "2026-12-13")
        self.assertEqual(self.q.due(DAY), [])
        self.assertEqual([c.id for c in self.q.due(DAY + timedelta(days=1))], [card.id])

    def test_clean_climbs_boxes_then_retires(self):
        card = self.q.add("Heaps: k closest points", "coding", DAY)
        today = DAY
        for box, wait in zip(range(2, 6), rq.INTERVALS[1:]):
            card = self.q.grade(card.id, "clean", today)
            self.assertEqual(card.box, box)
            self.assertEqual(card.due, (today + timedelta(days=wait)).isoformat())
            today = date.fromisoformat(card.due)
        card = self.q.grade(card.id, "clean", today)
        self.assertTrue(card.retired)
        self.assertEqual(self.q.summary(today)["active"], 0)

    def test_miss_resets_and_shaky_keeps_box(self):
        card = self.q.add("Story: code review conflict", "behavioral", DAY)
        self.q.grade(card.id, "clean", DAY)
        self.q.grade(card.id, "clean", DAY)
        self.assertEqual(self.q.cards[card.id].box, 3)
        card = self.q.grade(card.id, "shaky", DAY)
        self.assertEqual((card.box, card.due), (3, "2026-12-19"))
        card = self.q.grade(card.id, "miss", DAY)
        self.assertEqual((card.box, card.due), (1, "2026-12-13"))

    def test_adding_same_title_again_resets_instead_of_duplicating(self):
        card = self.q.add("Mental math: percentages", "quant", DAY)
        self.q.grade(card.id, "clean", DAY)
        again = self.q.add("mental math: Percentages ", "quant", DAY)
        self.assertEqual(again.id, card.id)
        self.assertEqual(again.box, 1)
        self.assertEqual(len(self.q.cards), 1)

    def test_due_orders_most_overdue_then_weakest(self):
        a = self.q.add("A", "coding", DAY)
        b = self.q.add("B", "coding", DAY - timedelta(days=3))
        c = self.q.add("C", "quant", DAY)
        self.q.grade(c.id, "clean", DAY - timedelta(days=2))  # box 2, due DAY + 1, same as A
        due = self.q.due(DAY + timedelta(days=5))
        self.assertEqual([x.id for x in due], [b.id, a.id, c.id])
        self.assertEqual([x.id for x in self.q.due(DAY + timedelta(days=5), kind="quant")], [c.id])

    def test_round_trip_and_bad_input(self):
        card = self.q.add("Design: rate limiter", "design", DAY, source="mock 2026-12-12", tags=["scale"])
        self.q.save()
        loaded = rq.Queue(self.path)
        self.assertEqual(loaded.cards[card.id].tags, ["scale"])
        with self.assertRaises(ValueError):
            loaded.add("x", "sales", DAY)
        with self.assertRaises(ValueError):
            loaded.grade("R999", "clean", DAY)
        with self.assertRaises(ValueError):
            loaded.grade(card.id, "great", DAY)

    def test_cli_due_lists_every_kind_by_default(self):
        home = Path(self.tmp.name) / "home"
        support.coach_json("review", "add", "--title", "Sliding window", "--kind", "coding",
                           "--today", "2026-12-12", home=home)
        support.coach_json("review", "add", "--title", "Bayes", "--kind", "quant", "--today", "2026-12-12", home=home)
        due = support.coach_json("review", "due", "--today", "2026-12-14", home=home)
        self.assertEqual(sorted(d["kind"] for d in due), ["coding", "quant"])
        proc = support.coach("review", "grade", "--id", "nope", "--grade", "clean", home=home)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no card", proc.stderr)


if __name__ == "__main__":
    unittest.main()
