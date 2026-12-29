import unittest

from insights import validate_exports


class InsightTests(unittest.TestCase):
    def test_legacy_export_and_distinct_openings(self):
        validate_exports([])
        validate_exports([
            {'id': 'legacy'},
            {'id': 'a', 'opening': 'Vimal first', 'pair': 'ab', 'duration': 8,
             'insights': [dict(hours=24, reach=2, watch=12.5, shares=4, saves=0),
                          dict(hours=72, reach=30, skip=0), dict(hours=168, reach=62, skip=100)]},
            {'id': 'b', 'opening': 'Child first', 'pair': 'ab',
             'insights': [dict(hours=24, reach=4, saves=1)]}
        ])

    def test_invalid_values(self):
        sample = dict(hours=24, reach=100, watch=4.2)
        for invalid in (
                None, [None], [{'reach': 4, 'hours': 24}], [sample, sample],
                [dict(sample, hours=36)], [dict(sample, skip=101)], [dict(sample, skip=-1)],
                [dict(sample, shares=0.5)], [dict(sample, saves=-1)], [dict(sample, saves=True)],
                [dict(sample, watch=float('nan'))], [dict(sample, watch=float('inf'))],
                [dict(sample, reach=0)], [dict(sample, reach='5')], [dict(sample, best=True)]):
            with self.subTest(insights=invalid), self.assertRaises(ValueError):
                validate_exports([dict(id='a', insights=invalid)])
