import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests

from scripts import fetch_funds as m

class DailyFallbackTests(unittest.TestCase):
    def test_stable_cache_excludes_unsafe_and_labels_verified_quotes_pending(self):
        source = {"funds":[
            {"code":"016295", "name":"历史异动E", "nav_date":"2026-12-24",
             "history_quality":{"status":"screened"}, "return_3y":102.27},
            {"code":"999991", "name":"未筛查A", "nav_date":"2026-12-24"},
            {"code":"999992", "name":"通过筛查A", "nav_date":"2026-12-24",
             "history_quality":{"status":"screened"}, "verification":{"status":"verified","source_date":"2026-12-24"},
             "signal":"分批观察", "return_3y":8, "score":72},
        ]}
        original=copy.deepcopy(source)
        group=m.cached_group("stable",source)
        self.assertEqual(group["collection_status"],"cached")
        self.assertEqual([f["code"] for f in group["funds"]],["999992"])
        self.assertEqual(group["funds"][0]["verification"]["status"],"pending")
        self.assertIn("暂缓",group["funds"][0]["signal"])
        self.assertEqual(group["history_review"][0]["return_3y"],102.27)
        self.assertEqual(source,original)
        self.assertEqual(m.cached_group("stable",{"funds":source["funds"][:2]})["collection_status"],"unavailable")

    def test_all_ranking_requests_failed_preserves_existing_file(self):
        with patch.object(m,"collect_candidates",side_effect=requests.ConnectionError("offline")), \
             patch.object(m,"load_previous_groups",return_value={}), \
             patch.object(m,"save_output") as save:
            with self.assertRaisesRegex(RuntimeError,"retaining the last"):
                m.main()
            save.assert_not_called()

    def test_partial_failure_continues_other_buckets(self):
        good={"code":"999992","name":"上次稳健A","nav_date":"2026-12-24","score":70,
              "history_quality":{"status":"screened"},"verification":{"status":"verified"}}
        def collect(session,bucket):
            if bucket=="stable": raise requests.ConnectionError("offline")
            return [],100,[]
        with patch.object(m,"collect_candidates",side_effect=collect), \
             patch.object(m,"load_previous_groups",return_value={"stable":{"funds":[good]}}),\
             patch.object(m,"fetch_sina_quotes",return_value={}),\
             patch.object(m,"save_output") as save:
            m.main()
        groups,count=save.call_args.args
        self.assertEqual(count,200)
        self.assertEqual(groups[0]["collection_status"],"cached")
        self.assertEqual(groups[0]["funds"][0]["verification"]["status"],"pending")
        self.assertEqual([g["collection_status"] for g in groups[1:]],["current","current"])

    def test_cached_score_is_not_charted_as_new_observation(self):
        previous = {"funds":[{"code":"999992", "name":"上次稳健A", "nav_date":"2026-12-24",
                    "score":70,"return_1y":2.5,"history_quality":{"status":"screened"},
                    "verification":{"status":"verified"}}]}
        group = m.cached_group("stable", previous)
        current = {"id":"balanced","label":"均衡观察","funds":[{"code":"999993","nav_date":"2026-12-25",
                   "score":75,"return_1y":5,"verification":{"status":"verified"}}],"collection_status":"current"}
        with TemporaryDirectory() as root, patch.object(m,"DATA_DIR",Path(root)):
            m.save_output([group,current],100)
            report=json.loads((Path(root)/"funds.json").read_text())
            history=json.loads((Path(root)/"history.json").read_text())[-1]
        self.assertEqual(report["summary"]["verified_count"],1)
        self.assertEqual(report["summary"]["pending_count"],1)
        self.assertEqual(report["summary"]["cached_groups"],["稳健观察"])
        self.assertIsNone(history["scores"]["stable"])
        self.assertEqual(history["scores"]["balanced"],75)

    def test_zero_ranking_rows_is_failure_not_fresh_empty(self):
        def collect(session,bucket):
            if bucket=="stable": return [],0,[]
            return [],100,[]
        with patch.object(m,"collect_candidates",side_effect=collect),\
             patch.object(m,"load_previous_groups",return_value={}),\
             patch.object(m,"fetch_sina_quotes",return_value={}),\
             patch.object(m,"save_output") as save:
            m.main()
        groups,_=save.call_args.args
        self.assertEqual(groups[0]["collection_status"],"unavailable")
        self.assertEqual(groups[0]["funds"],[])

if __name__=="__main__":
    unittest.main()
