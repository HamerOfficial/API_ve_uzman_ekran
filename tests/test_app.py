from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from wsgiref.util import setup_testing_defaults

from app import CASES, create_app, read_input


def pair(case):
    expected, observed = map(read_input, CASES[case])
    return {"expected": expected, "observed": observed}


class AppTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.review_file = Path(temporary.name) / "review_decisions.json"
        self.app = create_app(review_path=self.review_file)

    def request(self, route, data=None):
        path, _, query = route.partition("?")
        environ = {}
        setup_testing_defaults(environ)
        environ.update(PATH_INFO=path, QUERY_STRING=query)
        if data is not None:
            raw = json.dumps(data).encode()
            environ.update(REQUEST_METHOD="POST", CONTENT_TYPE="application/json",
                           CONTENT_LENGTH=str(len(raw)))
            environ["wsgi.input"] = BytesIO(raw)

        headers = []
        payload = b"".join(self.app(environ, lambda status, fields: headers.append(status)))
        return int(headers[0].split()[0]), json.loads(payload)

    def test_matching_example_has_no_findings(self):
        status, data = self.request("/api/compare", pair("dogru"))
        self.assertEqual(status, 200)
        self.assertEqual(data["findings"], [])
        self.assertEqual(data["form_decision"], "uygun")
        self.assertNotIn("final_decision", data)

    def test_faulty_example_has_two_mismatches(self):
        status, data = self.request("/api/compare", pair("hatali"))
        self.assertEqual(status, 200)
        self.assertEqual(
            [(f["id"], f["status"], f["message"], f["form_decision"]) for f in data["findings"]],
            [
                ("screw_count", "mismatch", "Beklenen 4, gözlenen 3", "uygun"),
                ("label", "mismatch", "Beklenen B, gözlenen A", "uygun"),
            ],
        )

    def test_uncertain_image_never_creates_a_definite_mismatch(self):
        payload = pair("hatali")
        payload["observed"]["uncertain"] = True
        status, data = self.request("/api/compare", payload)
        self.assertEqual(status, 200)
        self.assertEqual([f["status"] for f in data["findings"]], ["needs_review", "needs_review"])

    def test_missing_observation_is_uncertain_only_for_that_field(self):
        payload = pair("hatali")
        payload["observed"]["screw_count"] = None
        status, data = self.request("/api/compare", payload)
        self.assertEqual(status, 200)
        self.assertEqual([f["status"] for f in data["findings"]], ["needs_review", "mismatch"])
        self.assertIsNone(data["findings"][0]["observed"])

    def test_product_code_mismatch_stops_comparison(self):
        payload = pair("hatali")
        payload["observed"]["product_code"] = "OTHER"
        status, data = self.request("/api/compare", payload)
        self.assertEqual(status, 400)
        self.assertIn("Ürün kodları farklı", data["error"])
        self.assertNotIn("findings", data)

    def test_rejects_invalid_types_and_regions(self):
        payload = pair("hatali")
        payload["expected"]["screw_count"] = True
        status, data = self.request("/api/compare", payload)
        self.assertEqual(status, 400)
        self.assertIn("expected.screw_count", data["error"])
        payload = pair("hatali")
        payload["observed"]["evidence"]["label_region"] = [1, 3, 0, 4]
        status, data = self.request("/api/compare", payload)
        self.assertEqual(status, 400)
        self.assertIn("observed.evidence.label_region", data["error"])

    def test_review_actions_persist_and_keep_original_observation(self):
        _, comparison = self.request("/api/case?case=hatali")
        key = comparison["comparison_id"]
        review = {"comparison_id": key, "finding_id": "screw_count", "action": "approve"}
        self.assertEqual(self.request("/api/review?case=hatali", review)[0], 200)
        status, data = self.request("/api/review?case=hatali", {
            **review, "finding_id": "label", "action": "correct", "corrected_observed": "B",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["original_observed"], "A")
        self.assertEqual(data["corrected_observed"], "B")

        self.app = create_app(review_path=self.review_file)
        _, reloaded = self.request("/api/case?case=hatali")
        persisted = json.loads(self.review_file.read_text(encoding="utf-8"))
        self.assertEqual(reloaded["reviews"], persisted[key])
        self.assertEqual(reloaded["reviews"]["screw_count"]["action"], "approve")
        self.assertEqual(reloaded["reviews"]["label"]["corrected_observed"], "B")
        self.assertEqual(reloaded["observed"]["label"], "A")

        self.assertEqual(self.request("/api/review?case=hatali", {**review, "action": "reject"})[0], 200)
        _, reloaded = self.request("/api/case?case=hatali")
        self.assertEqual(reloaded["reviews"]["screw_count"]["action"], "reject")
        self.assertEqual(reloaded["reviews"]["label"]["action"], "correct")

    def test_invalid_reviews_do_not_create_a_record(self):
        _, comparison = self.request("/api/case?case=hatali")
        review = {"comparison_id": comparison["comparison_id"], "finding_id": "screw_count",
                  "action": "correct", "corrected_observed": -1}
        self.assertEqual(self.request("/api/review?case=hatali", review)[0], 400)
        stale = {**review, "comparison_id": "old-input", "corrected_observed": 4}
        self.assertEqual(self.request("/api/review?case=hatali", stale)[0], 400)
        self.assertFalse(self.review_file.exists())


if __name__ == "__main__":
    unittest.main()
