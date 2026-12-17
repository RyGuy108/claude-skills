import unittest

from {{package}}.cli import main


class CliTests(unittest.TestCase):
    def test_runs(self):
        self.assertEqual(main([]), 0)


if __name__ == "__main__":
    unittest.main()
