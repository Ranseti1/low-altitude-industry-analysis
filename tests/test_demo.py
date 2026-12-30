"""Boundary assertions on the independently fabricated demo cases."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import demo_pipeline  # noqa: E402


class DemoBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = demo_pipeline.run()

    def test_latest_update_and_rename_mapping(self):
        entities = {e["entity_key"]: e for e in self.result["entities"]}
        main = entities["DEMO-CODE-0001"]
        self.assertEqual(main["current_name"], "示例云翼航空科技有限公司")
        self.assertEqual(main["source_record_id"], "REC03")
        self.assertIn("示例云翼制造有限公司", main["history_names"])
        self.assertIn("示例云翼制造（南区）有限公司", main["history_names"])
        self.assertEqual(main["status"], "同码多记录待核")

    def test_similar_and_conflicting_names_not_merged(self):
        types = {a["type"] for a in self.result["anomalies"]}
        self.assertIn("相近名称不同主体提示", types)
        self.assertIn("同名不同码冲突", types)
        entities = {e["entity_key"]: e for e in self.result["entities"]}
        self.assertEqual(entities["DEMO-CODE-0003"]["status"], "同名不同码冲突待核")
        self.assertEqual(entities["DEMO-CODE-0004"]["status"], "同名不同码冲突待核")

    def test_sales_does_not_support_manufacturing(self):
        scope = self.result["scope"]
        self.assertFalse(any(
            r["entity_key"] == "DEMO-CODE-0002"
            and r["segment_id"] == "01-10"
            and r["decision"] == "支持"
            for r in scope
        ))
        self.assertTrue(any(
            r["entity_key"] == "DEMO-CODE-0001"
            and r["segment_id"] == "01-10"
            and r["decision"] == "支持"
            for r in scope
        ))

    def test_negative_and_confusable_terms(self):
        scope = self.result["scope"]
        self.assertFalse(any(
            r["entity_key"] == "DEMO-CODE-0006"
            and r["segment_id"] == "01-09"
            and r["decision"] == "支持"
            for r in scope
        ))
        self.assertFalse(any(
            r["entity_key"] in ("DEMO-CODE-0007", "DEMO-CODE-0008")
            and r["segment_id"] == "01-10"
            and r["decision"] == "支持"
            for r in scope
        ))

    def test_high_similarity_is_not_evidence(self):
        semantic = self.result["semantic"]
        high = next(
            r for r in semantic
            if r["entity_label"] == "示例云翼公务航空服务有限公司" and r["segment_id"] == "01-09"
        )
        self.assertGreaterEqual(float(high["mock_similarity"]), 0.85)
        self.assertEqual(high["decision"], "不支持")
        low_but_supported = next(
            r for r in semantic
            if r["entity_label"] == "示例星河低空基建有限公司" and r["segment_id"] == "03-01"
        )
        self.assertLess(float(low_but_supported["mock_similarity"]), 0.70)
        self.assertEqual(low_but_supported["decision"], "支持")
        pending = next(
            r for r in semantic
            if r["entity_label"] == "示例云翼制造（南区）有限公司"
        )
        self.assertEqual(pending["decision"], "待定")

    def test_patent_roles_and_strength(self):
        patents = {r["link_id"]: r for r in self.result["patent"]}
        self.assertIn("A", patents["L01"]["evidence"])
        self.assertIn("B", patents["L01"]["evidence"])
        self.assertIn("历史名称映射", patents["L01"]["note"])
        self.assertIn("E", patents["L02"]["evidence"])
        self.assertEqual(patents["L05"]["strength"], "待核")
        self.assertEqual(patents["L06"]["strength"], "待核")
        self.assertEqual(patents["L07"]["evidence"], "D")
        self.assertEqual(patents["L07"]["strength"], "不计有效支持")
        self.assertEqual(patents["L08"]["evidence"], "F")
        self.assertIn("受让人", patents["L04"]["note"])


if __name__ == "__main__":
    unittest.main()
