"""Tests: each measure is checked against 6 hand-made rows with a known answer."""
import unittest
import pandas as pd
import measures

TARGETS = pd.DataFrame({
    "COMP_TYPE": ["LEAKAGE", "NO WATER", "LOW PRESSURE",
                  "SEWER OVERFLOW", "CONTAMINATED WATER", "METER FAULT"],
    "TIME_ALLOWED_HRS": [24, 12, 48, 8, 24, 72],
})

# Dates are written in the 3 real formats on purpose, so parsing is tested too.
RAW = pd.DataFrame({
    "COMP_NO":   ["A1", "A2", "A3", "A4", "A5", "A6"],
    "COMP_TYPE": ["LEAKAGE", "LEAK", "NO WATER", "LOW PR.",
                  "SEWER OVERFLOW", "METER FAULT"],
    "REG_DT": ["2026-01-01T09:00:00", "01-01-2026 09:00", "01/01/26 09:00 AM",
               "2026-01-01T09:00:00", "01-01-2026 09:00", "01-01-2026 09:00"],
    "CLOSE_DT": ["2026-01-01T10:00:00", "01-01-2026 13:00", "02/01/26 09:00 AM",
                 "2026-01-01T19:00:00", None, None],
    "STATUS": ["CLOSED", "closed", "RESOLVED", "CLOSED", "OPEN", "in progress"],
})
# Hours to close of the 4 closed cases: 1, 4, 24, 10


class TestMeasures(unittest.TestCase):
    def setUp(self):
        self.df = measures.prepare(RAW)

    def test_volume(self):
        self.assertEqual(measures.volume(self.df), 6)

    def test_median_time_to_close(self):
        # sorted 1, 4, 10, 24 -> middle = (4 + 10) / 2 = 7
        self.assertAlmostEqual(measures.median_time_to_close(self.df), 7.0)

    def test_p90_time_to_close(self):
        # 90th percentile of 1, 4, 10, 24 = 10 + 0.7 * (24 - 10) = 19.8
        self.assertAlmostEqual(measures.p90_time_to_close(self.df), 19.8)

    def test_open_backlog(self):
        # A5 is OPEN, A6 is IN PROGRESS
        self.assertEqual(measures.open_backlog(self.df), 2)

    def test_share_closed_within_allowed_time(self):
        # 1h<=24 yes, 4h<=24 yes, 24h<=12 NO, 10h<=48 yes -> 3 of 4 = 75%
        self.assertAlmostEqual(
            measures.share_closed_within_allowed_time(self.df, TARGETS), 75.0)


if __name__ == "__main__":
    unittest.main()
