import unittest

from basket import count


class BasketTests(unittest.TestCase):
    def test_counts_both_fruits(self):
        self.assertEqual(count(3, 2), 5)

    def test_rejects_negative_counts(self):
        with self.assertRaises(ValueError):
            count(2, -1)
