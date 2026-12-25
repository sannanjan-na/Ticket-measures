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
    "ZONE": ["Z-01", "ZONE 1", "Zone 2", "ZONE-2", None, "ZONE 7A"],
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

    def test_clean_zone(self):
        self.assertEqual(measures.clean_zone("Z-01"), "ZONE 1")
        self.assertEqual(measures.clean_zone("Zone 10"), "ZONE 10")
        self.assertEqual(measures.clean_zone("ZONE-4"), "ZONE 4")
        self.assertEqual(measures.clean_zone("ZONE 7A"), "ZONE 7A")
        self.assertEqual(measures.clean_zone(None), "UNKNOWN")

    def test_summer_preparedness(self):
        # NO WATER complaint A3 is in ZONE 2 (1 Jan), so it is outside Apr-Jun.
        # Hand-made April rows: 2 NO WATER in ZONE 1, 1 in ZONE 2, 1 LEAKAGE (ignored).
        raw = pd.DataFrame({
            "COMP_NO": ["B1", "B2", "B3", "B4"],
            "COMP_TYPE": ["NO WATER", "NO SUPPLY", "NO WATER", "LEAKAGE"],
            "REG_DT": ["05-04-2026 09:00"] * 4,
            "CLOSE_DT": [None] * 4,
            "STATUS": ["OPEN"] * 4,
            "ZONE": ["ZONE 1", "Z-01", "Zone 2", "ZONE 1"],
        })
        log = pd.DataFrame({
            "TRIP_DATE": ["10-04-2026", "11-04-2026", "12-04-2026", "01-08-2026"],
            "ZONE": ["Zone 1", "ZONE 1", "ZONE 2", "ZONE 1"],
            "TANKERS": [2, 3, 4, 9],  # the August trip must be ignored
        })
        res = measures.summer_preparedness(measures.prepare(raw), log)
        got = res.set_index("zone").to_dict("index")
        self.assertEqual(got["ZONE 1"], {"no_water_complaints": 2, "tankers_sent": 5})
        self.assertEqual(got["ZONE 2"], {"no_water_complaints": 1, "tankers_sent": 4})


if __name__ == "__main__":
    unittest.main()
