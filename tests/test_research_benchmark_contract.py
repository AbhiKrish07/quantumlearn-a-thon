"""The research smoke benchmark must not overstate what its proxy metrics prove."""
import sys
from pathlib import Path
import unittest
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.research_bench import summarize


class ResearchBenchmarkContract(unittest.TestCase):
    def test_structural_citation_and_keyword_metrics_are_not_claimed_as_truth(self):
        result = summarize([{
            "q": "fixture", "seconds": 1.0, "recall": 1.0, "coverage": 1.0,
            "grounded": 1.0, "cite_valid": True,
        }])
        self.assertEqual(result["citation_support"], "not measured (structural reference resolution only)")
        self.assertEqual(result["answer_correctness"], "not measured")
        self.assertIn("not independently expert-adjudicated", result["benchmark_status"])

    def test_candidate_gold_set_is_cited_and_never_mislabeled_adjudicated(self):
        corpus = json.loads((Path(__file__).resolve().parents[1] / "bench" / "expert_review_cases.json").read_text())
        self.assertEqual(corpus["adjudication"]["status"], "pending_independent_quantum_expert_review")
        self.assertGreaterEqual(len(corpus["cases"]), 8)
        ids = set(corpus["sources"])
        case_ids = set()
        for case in corpus["cases"]:
            self.assertNotIn(case["id"], case_ids)
            case_ids.add(case["id"])
            self.assertTrue(case["required_claims"])
            self.assertTrue(case["critical_errors"])
            self.assertTrue(set(case["source_ids"]) <= ids)
            self.assertTrue(all(c.strip() for c in case["required_claims"]))


if __name__ == "__main__":
    unittest.main()
