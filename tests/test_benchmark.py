import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from ifb import baseline, generator, metrics
from ifb.__main__ import main
from ifb.kz import bin_control_digit, bin_ok, iban_ok, iban_with_checksum


class KzRequisites(unittest.TestCase):
    def test_registry_iban_example(self):
        self.assertTrue(iban_ok("KZ86125KZT5004100100"))
        self.assertFalse(iban_ok("KZ86125KZT5004100101"))
        self.assertEqual(iban_with_checksum("KZ", "125KZT5004100100"), "KZ86125KZT5004100100")

    def test_bin_round_trip(self):
        first = "15014000012"
        self.assertTrue(bin_ok(first + str(bin_control_digit(first))))
        self.assertFalse(bin_ok("12345"))
        self.assertFalse(bin_ok(None))


class Generator(unittest.TestCase):
    def test_deterministic_for_a_seed(self):
        a = json.dumps(generator.generate(120, 7), ensure_ascii=False, sort_keys=True)
        b = json.dumps(generator.generate(120, 7), ensure_ascii=False, sort_keys=True)
        self.assertEqual(hashlib.sha256(a.encode()).hexdigest(), hashlib.sha256(b.encode()).hexdigest())

    def test_requisites_are_valid_unless_the_scenario_breaks_them(self):
        _, cases = generator.generate(400, 11, weights=generator.HARD_WEIGHTS)
        for c in cases:
            doc, scenario = c["document"], c["label"]["scenario"]
            if doc["bin"] and scenario != "bin_invalid":
                self.assertTrue(bin_ok(doc["bin"]), c["case_id"])
            if doc["iban"]:
                self.assertTrue(iban_ok(doc["iban"]), c["case_id"])

    def test_labels_match_scenarios(self):
        _, cases = generator.generate(300, 12, weights=generator.HARD_WEIGHTS)
        for c in cases:
            flag, finding = generator.SCENARIOS[c["label"]["scenario"]]
            self.assertEqual((c["label"]["should_flag"], c["label"]["expected_finding"]), (flag, finding))

    def test_clean_items_add_up(self):
        _, cases = generator.generate(300, 13)
        for c in cases:
            d = c["document"]
            if c["label"]["scenario"] == "normal":
                total = sum(float(i["total"]) for i in d["items"])
                self.assertAlmostEqual(total, float(d["amount"]), places=2)


class Scoring(unittest.TestCase):
    def test_metrics_on_known_confusion(self):
        cases = [{"case_id": str(i), "label": {"should_flag": e, "scenario": "x", "expected_finding": None}}
                 for i, e in enumerate([True, True, False, False])]
        preds = [{"case_id": str(i), "flag": f, "findings": []} for i, f in enumerate([True, False, True, False])]
        r = metrics.score(cases, preds)
        self.assertEqual((r["TP"], r["FN"], r["FP"], r["TN"]), (1, 1, 1, 1))
        self.assertEqual(r["precision"], 0.5)
        self.assertEqual(r["false_positive_rate"], 0.5)

    def test_missing_prediction_is_an_error(self):
        cases = [{"case_id": "a", "label": {"should_flag": True, "scenario": "x", "expected_finding": None}}]
        with self.assertRaises(ValueError):
            metrics.score(cases, [])


class Baseline(unittest.TestCase):
    def test_solves_the_standard_tier_and_struggles_on_hard(self):
        worlds, cases = generator.generate(500, 303)
        std = metrics.score(cases, baseline.predict(cases, worlds))
        self.assertGreaterEqual(std["recall"], 0.99)
        worlds, cases = generator.generate(500, 505, weights=generator.HARD_WEIGHTS)
        hard = metrics.score(cases, baseline.predict(cases, worlds))
        self.assertLess(hard["precision"], 0.9)

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            main(["generate", "--split", "dev", "--n", "50", "--out", str(d / "data")])
            main(["baseline", str(d / "data"), "--out", str(d / "p.jsonl")])
            main(["evaluate", str(d / "data"), str(d / "p.jsonl"), "--markdown", str(d / "r.md")])
            self.assertIn("| recall |", (d / "r.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
