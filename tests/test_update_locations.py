import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from update_locations import merge, parse


class LocationsTest(unittest.TestCase):
    def test_parse_ignores_misplaced_points_and_other_formats(self):
        text = ('678278\t1.38\t103.76\nS678278\t1.38\t103.76\nSingapore 678278\t1.29\t103.99\n'
                '80000\t1.46\t103.74\nabc\t1\t2\n')
        self.assertEqual(parse(text), {'678278': [1.38, 103.76]})

    def test_merge_keeps_known_and_drops_unneeded(self):
        self.assertEqual(
            merge({'1', '2', '3'}, {'1': [1, 1], '2': [2, 2]}, {'2': [5, 5], '9': [9, 9]}), {'1': [1, 1], '2': [5, 5]})


if __name__ == '__main__':
    unittest.main()
