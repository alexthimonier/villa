"""Synthetic in-memory records only. These tests contain no observations from people."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import summarize_reviews as review

HERE = Path(__file__).resolve().parent


def page(sites):
    """Match make_review.py's compact data serialization with tiny synthetic view records."""
    raw = json.dumps(sites, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    digest = hashlib.sha256(raw.encode()).hexdigest()
    template = HERE / "review-template.html"
    layout = (template.read_text(encoding="utf-8") if template.exists() else
              "const sites=/*DATA*/null;\nconst digest='DATA_DIGEST';\n")
    return layout.replace("/*DATA*/null", raw).replace("DATA_DIGEST", digest), digest


class SyntheticReview(unittest.TestCase):
    def setUp(self):
        self.sites = [
            dict(id=key, xyz=[n, 2*n, 3*n], order=([2, 3] if n % 2 else [3, 2]),
                 views=[dict(name=method) for method in review.VIEWS])
            for n, key in enumerate(sorted(review.IDS), 1)
        ]
        # The synthetic layout has a separate commitment. Production checks stay pinned.
        stamp = review.fingerprint([[s["id"], s["xyz"], s["order"]] for s in self.sites])
        local = patch.object(review, "ASSIGNMENT_SHA256", stamp)
        local.start()
        self.addCleanup(local.stop)
        self.html, self.digest = page(self.sites)

    def form(self, locked=False):
        rows = []
        for n, site in enumerate(self.sites, 1):
            row = dict(zone=n, id=site["id"], xyz=site["xyz"][:], choice=None, note="")
            if locked:
                row["A"], row["B"] = [site["views"][i]["name"] for i in site["order"]]
            rows.append(row)
        rows[0].update(choice="A", note="SYNTHETIC TEST ONLY")
        return dict(format="pherc139-review-1", digest=self.digest, locked=locked, rows=rows)

    def summary(self, obj):
        return review.summarize(self.html, json.dumps(obj))

    def test_blind_and_revealed_represent_one_choice_vector(self):
        a, b = self.form(), self.form(True)
        for obj in (a, b):
            for row, value in zip(obj["rows"], ["A", "A", "B", "B", "both", "neither", "uncertain"]):
                row["choice"] = value
        b["rows"][0]["note"] = "Synthetic note edit"
        first, second = self.summary(a), self.summary(b)
        self.assertFalse(first.pop("locked"))
        self.assertTrue(second.pop("locked"))
        self.assertEqual(first, second)
        counts = first["all_sites"]
        self.assertEqual((counts["smooth_patch_only"], counts["half_patch_only"]), (2, 2))
        self.assertEqual((counts["both"], counts["neither"], counts["uncertain"]), (1, 1, 1))
        self.assertEqual((counts["answered"], counts["unanswered"]), (7, 13))
        self.assertEqual(counts["unanswered_zones"], list(range(8, 21)))
        reduced = first["without_w042"]
        self.assertEqual((reduced["sites"], reduced["answered"], reduced["unanswered"]), (16, 5, 11))
        self.assertEqual((reduced["both"], reduced["neither"]), (0, 0))
        b["rows"][0]["choice"] = "B"
        self.assertNotEqual(first["choice_fingerprint"], self.summary(b)["choice_fingerprint"])

    def test_both_is_a_single_response(self):
        obj = self.form(True)
        for row in obj["rows"]:
            row["choice"] = "both"
        for counts in [self.summary(obj)["all_sites"], self.summary(obj)["without_w042"]]:
            self.assertEqual(counts["answered"], counts["sites"])
            self.assertEqual(counts["both"], counts["sites"])
            self.assertEqual(counts["smooth_patch_only"] + counts["half_patch_only"], 0)

    def test_notes_are_not_votes(self):
        obj = self.form()
        obj["rows"][0]["choice"] = None
        report = self.summary(obj)
        self.assertNotIn("SYNTHETIC TEST ONLY", json.dumps(report))
        self.assertEqual(report["all_sites"]["answered"], 0)
        self.assertEqual(report["all_sites"]["unanswered_with_notes"], 1)
        self.assertEqual(report["all_sites"]["unanswered"], 20)
        obj["rows"][0]["note"] = " \t\n\ufeff"
        with self.assertRaises(ValueError):
            self.summary(obj)

    def test_invalid_assignments(self):
        for locked, update in [
            (False, {"zone": True}), (True, {"zone": 1.0}), (False, {"id": "test"}),
            (False, {"xyz": [True, 2, 3]}), (True, {"xyz": [1, 2, 2]}),
            (True, {"A": "half_patch", "B": "smooth_patch"}),
            (True, {"B": "peak_point"}), (False, {"A": "smooth_patch", "B": "half_patch"}),
        ]:
            with self.subTest(locked=locked, update=update):
                obj = self.form(locked)
                obj["rows"][0].update(update)
                with self.assertRaises(ValueError):
                    self.summary(obj)

    def test_missing_duplicate_reordered_and_mixed_rows(self):
        obj = self.form()
        rows = obj["rows"]
        revealed = self.form(True)["rows"]
        for invalid in [rows[:-1], [rows[0]] + rows, rows[::-1],
                        [rows[0], rows[0]] + rows[2:], [revealed[0]] + rows[1:],
                        rows + revealed]:
            with self.assertRaises(ValueError):
                self.summary(dict(obj, rows=invalid))
        with self.assertRaises(ValueError):
            self.summary([obj, self.form(True)])

    def test_invalid_answers(self):
        for value in ["a", "", "yes", "half_patch", {}, [], True, 0, 0.1]:
            obj = self.form()
            obj["rows"][0]["choice"] = value
            with self.assertRaises(ValueError):
                self.summary(obj)
        obj = self.form()
        obj["rows"][0]["note"] = "🧪"*800
        self.summary(obj)
        for note in [False, {}, "🧪"*801, "x"*1601]:
            obj["rows"][0]["note"] = note
            with self.assertRaises(ValueError):
                self.summary(obj)

    def test_invalid_envelope_and_duplicate_keys(self):
        for change in ({"format": "pherc139-review-2"}, {"digest": "f"*64},
                       {"locked": 0}, {"locked": "false"}, {"extra": True}):
            with self.assertRaises(ValueError):
                self.summary(dict(self.form(), **change))
        raw = json.dumps(self.form())
        for invalid in [raw + raw, raw.replace('"choice": "A"', '"choice": "B", "choice": "A"'),
                        raw.replace('"choice": "A"', '"choice": NaN')]:
            with self.assertRaises(ValueError):
                review.summarize(self.html, invalid)

    def test_tampering_with_html(self):
        with self.assertRaises(ValueError):
            review.read_assignment(self.html.replace("peak_point", "peak_pointx"))
        with self.assertRaises(ValueError):
            review.read_assignment(self.html + "\n" + self.html)
        with self.assertRaises(ValueError):
            review.read_assignment(page(self.sites[:3])[0])
        self.sites[0]["order"].reverse()
        # Even a recomputed embedded digest cannot override the frozen assignment.
        with self.assertRaises(ValueError):
            review.read_assignment(page(self.sites)[0])
        self.sites[0]["order"] = [0, 1]
        with self.assertRaises(ValueError):
            review.read_assignment(page(self.sites)[0])

    def test_cli_allows_only_one_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            page_path = Path(tmp) / "artificial.html"
            json_path = Path(tmp) / "synthetic.json"
            page_path.write_text(self.html, encoding="utf-8")
            json_path.write_text(json.dumps(self.form()), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                review.main([str(page_path), str(json_path)])
            self.assertEqual(json.loads(out.getvalue())["all_sites"]["answered"], 1)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                review.main([str(page_path), str(json_path), str(json_path)])
            self.assertEqual(exc.exception.code, 2)


class GeneratedPage(unittest.TestCase):
    def test_real_assignment_only_if_available(self):
        html = HERE / "revue-pherc139.html"
        if not html.is_file():
            self.skipTest("Full page has not been generated here")
        _, items = review.read_assignment(html.read_text(encoding="utf-8"))
        self.assertEqual(len(items), 20)
        self.assertEqual(sum(site[2] == [2, 3] for site in items), 10)


if __name__ == "__main__":
    unittest.main()
