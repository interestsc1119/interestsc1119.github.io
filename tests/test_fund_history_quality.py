import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from scripts.fund_history_quality import audit_history, confirmed_quality, load_policy, quarantine
from scripts import fetch_funds, render_funds

TZ = ZoneInfo("Asia/Hong_Kong")
AS_OF = date(2026, 12, 24)
POLICY = load_policy()

def history(spikes=None, start=date(2023, 12, 24), end=AS_OF):
    spikes = spikes or {}
    rows = []
    day = start
    while day <= end:
        if day.weekday() < 5:
            value, money = spikes.get(day, (0.05, ""))
            rows.append({"x": int(datetime.combine(day, datetime.min.time(), TZ).timestamp() * 1000),
                         "y": 1.1, "equityReturn": value, "unitMoney": money})
        day += timedelta(days=1)
    return rows

def candidate(code, name):
    return {"code": code, "name": name, "age_years": 4, "nav_date": AS_OF.isoformat(),
            "return_1y": 3, "return_3y": 8, "return_3y_annualized": 2.6,
            "return_6m": 1.5, "return_1m": 0.2, "return_3m": 1, "unit_nav": 1.1}

class FundHistoryTests(unittest.TestCase):
    def test_confirmed_cases_and_lookback_expiry(self):
        self.assertEqual({e["code"] for e in POLICY["events"]}, {"016295","003809","014259","010768"})
        for code in ("016295","003809","014259","010768"):
            self.assertEqual(confirmed_quality(code, AS_OF, POLICY)["status"], "confirmed_event")
        self.assertIsNotNone(confirmed_quality("016295", date(2027,9,18), POLICY))
        self.assertIsNone(confirmed_quality("016295", date(2027,9,19), POLICY))
        self.assertIsNone(confirmed_quality("016294", AS_OF, POLICY))

    def test_clean_and_older_than_400_days(self):
        self.assertEqual(audit_history("000001", history(), AS_OF, POLICY)["status"], "screened")
        audit = audit_history("000001", history({date(2024,9,18):(87.13,"")}), AS_OF, POLICY)
        self.assertEqual(audit["status"], "review_required")
        self.assertEqual(audit["events"][0]["daily_return_pct"], 87.13)
        self.assertNotIn("大额赎回", audit["label"])

    def test_negative_spike_and_distribution(self):
        d = date(2026,10,13)
        rows = history({d: (-3.0, "每份分红/折算提示")})
        audit = audit_history("000001", rows, AS_OF, POLICY)
        self.assertEqual(audit["status"], "review_required")
        self.assertIn("分红", audit["events"][0]["corporate_action_hint"])
        checked = {**POLICY, "events": POLICY["events"] + [
            {"code": "000001", "event_date": str(d), "nav_date": str(d),
             "source": "https://example.com/disclosure", "type": "verified_non_distorting"}]}
        self.assertEqual(audit_history("000001", rows, AS_OF, checked)["status"], "screened")
        self.assertEqual(audit_history("000002", rows, AS_OF, checked)["status"], "review_required")

    def test_incomplete_data_and_recent_date(self):
        self.assertEqual(audit_history("000001", history(start=date(2025,1,1)), AS_OF, POLICY)["status"], "incomplete")
        self.assertEqual(audit_history("000001", history(end=AS_OF-timedelta(days=1)), AS_OF, POLICY)["status"], "incomplete")
        rows = history()
        rows[10]["equityReturn"] = None
        self.assertEqual(audit_history("000001", rows, AS_OF, POLICY)["status"], "incomplete")

    def test_quarantine_preserves_raw_returns(self):
        fund = {**candidate("016295","新华利率债债券E"),"score":79.6,"risk_label":"较低历史波动"}
        result = quarantine(fund, confirmed_quality("016295", AS_OF, POLICY))
        self.assertEqual(result["return_3y"], fund["return_3y"])
        self.assertNotIn("score", result)
        self.assertEqual(fund["score"],79.6)
        html = render_funds.render_history_review([result])
        self.assertIn("暂不参与同类排名", html)
        self.assertIn("2024-09-18", html)
        self.assertIn("87.13%", html)
        self.assertNotIn("同类得分", html)

    def test_exclude_before_scoring_and_refill(self):
        rows = [candidate("016295", "新华利率债债券E")]
        rows += [candidate(str(100000+i), f"测试债券{i}A") for i in range(16)]
        def metrics(session, fund, policy):
            if fund["code"] == "100000":
                return {"history_quality": {"status":"review_required","label":"历史异常","events":[]}}
            return {"annualized_return_1y": 3, "annualized_volatility": 1, "max_drawdown_1y": -1,
                    "positive_day_ratio": 70, "history_quality":{"status":"screened"}}
        with patch.object(fetch_funds, "fetch_ranking", return_value=rows), \
                patch.object(fetch_funds, "fetch_nav_metrics", side_effect=metrics), \
                patch.object(fetch_funds.time, "sleep"):
            ranked, count, review = fetch_funds.collect_candidates(None, "stable")
        self.assertEqual(count,17)
        self.assertEqual(len(ranked),14)
        self.assertIn("100014",{f["code"] for f in ranked})
        self.assertEqual({f["code"] for f in review},{"016295","100000"})
        self.assertTrue(all("score" in f for f in ranked))
        self.assertTrue(all("score" not in f for f in review))

if __name__ == "__main__":
    unittest.main()
