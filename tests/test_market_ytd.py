import unittest
from datetime import date, timedelta
from unittest.mock import patch

from scripts import fetch_markets as markets
from scripts.render_markets import render_index_cards


class MarketYTDTests(unittest.TestCase):
    def setUp(self):
        self.config = next(c for c in markets.INDEXES if c["id"] == "sp500")

    def test_sp500_live_example(self):
        rows = [
            {"date": "2025-12-30", "close": 6896.24},
            {"date": "2025-12-31", "close": 6845.50},
            {"date": "2026-01-02", "close": 6858.47},
            {"date": "2026-12-24", "close": 7430.9302},
        ]
        self.assertEqual(markets.ytd_metrics(rows[-1], rows), {
            "return_ytd": 8.55, "ytd_base_date": "2025-12-31", "ytd_base_close": 6845.5
        })

    def test_rollover_uses_market_date_not_wall_clock(self):
        rows = [
            {"date": "2025-12-31", "close": 80},
            {"date": "2026-12-31", "close": 100},
            {"date": "2027-01-04", "close": 103},
        ]
        self.assertEqual(markets.ytd_metrics(rows[-1], rows)["return_ytd"], 3.0)
        # A stale December snapshot must still use its own calendar year.
        self.assertEqual(markets.ytd_metrics(rows[-2], rows)["return_ytd"], 25.0)

    def test_missing_or_invalid_base_displays_unavailable(self):
        rows = [{"date": "2026-06-01", "close": 80},
                {"date": "2026-12-30", "close": 99},
                {"date": "2026-12-31", "close": 0},
                {"date": "2027-01-04", "close": 103}]
        result = markets.ytd_metrics(rows[-1], rows)
        self.assertIsNone(result["return_ytd"])
        self.assertIsNone(result["ytd_base_date"])
        self.assertIn('今年以来</span><strong class="flat">—', render_index_cards([result]))

    def test_conflicting_year_end_close_is_not_used(self):
        rows = [{"date": "2026-12-31", "close": 100},
                {"date": "2026-12-31", "close": 101},
                {"date": "2027-01-04", "close": 103}]
        self.assertIsNone(markets.ytd_metrics(rows[-1], rows)["return_ytd"])

    def test_extended_history_does_not_change_risk_or_other_returns(self):
        rows = [{"date": (date(2026, 1, 2) + timedelta(days=i)).isoformat(), "close": 100+i}
                for i in range(100)]
        base = [{"date": "2025-12-31", "close": 98}]
        original = markets.build_index_metrics(self.config, rows, None)
        with patch.object(markets, "fetch_yahoo_history", return_value=base) as fetch:
            extra = markets.supplemental_ytd_history(self.config, rows)
            fetch.assert_called_once_with("^GSPC", history_range="2y")
        actual = markets.build_index_metrics(self.config, rows, None, extra)
        self.assertEqual(actual["return_ytd"], 103.06)
        self.assertIsNone(original["return_ytd"])
        keys = {"return_ytd", "ytd_base_date", "ytd_base_close"}
        self.assertEqual({k:v for k,v in actual.items() if k not in keys},
                         {k:v for k,v in original.items() if k not in keys})

    def test_normal_history_avoids_extra_fetch_and_failure_is_safe(self):
        rows = [{"date": "2026-12-31", "close": 100}, {"date": "2027-01-04", "close": 103}]
        with patch.object(markets, "fetch_yahoo_history") as fetch:
            self.assertEqual(markets.supplemental_ytd_history(self.config, rows), [])
            fetch.assert_not_called()
        with patch.object(markets, "fetch_yahoo_history", side_effect=OSError("unavailable")):
            self.assertEqual(markets.supplemental_ytd_history(self.config, rows[1:]), [])


if __name__ == "__main__":
    unittest.main()
