"""Synthetic fixtures for the physical acceptance tracker, not physical evidence."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from tools.physical_acceptance import CHECKS, main, summarize, template

RELEASE = "a" * 40
CONDITIONS = ["even-light", "low-light"]


class PhysicalAcceptanceTests(unittest.TestCase):
    def test_initial_matrix_is_pending(self):
        report = summarize(template(RELEASE, CONDITIONS), RELEASE, CONDITIONS)
        self.assertEqual(report["counts"]["pending"], 2 * len(CHECKS))
        self.assertFalse(report["all_recorded_pass"])

    def test_missing_and_failed_rows_block_completion(self):
        rows = template(RELEASE, CONDITIONS)
        rows.pop()
        rows[0].update(status="fail", observation="Synthetic fixture")
        report = summarize(rows, RELEASE, CONDITIONS)
        self.assertEqual(report["counts"]["missing"], 1)
        self.assertEqual(report["counts"]["fail"], 1)
        self.assertFalse(report["all_recorded_pass"])

    def test_all_recorded_pass_is_not_certification(self):
        rows = template(RELEASE, CONDITIONS)
        for row in rows:
            row.update(status="pass", observation="Synthetic fixture")
        report = summarize(rows, RELEASE, CONDITIONS)
        self.assertTrue(report["all_recorded_pass"])
        self.assertIn("not accuracy certification", report["qualification"])
        self.assertNotIn("Synthetic fixture", str(report))

    def test_reject_duplicate_wrong_release_and_empty_observation(self):
        for variant in ("duplicate", "wrong_release", "empty_observation",
                        "unknown_check", "unknown_status"):
            with self.subTest(variant=variant):
                rows = template(RELEASE, CONDITIONS)
                if variant == "duplicate":
                    rows.append(rows[0].copy())
                elif variant == "wrong_release":
                    rows[0]["release"] = "b" * 40
                elif variant == "empty_observation":
                    rows[0]["status"] = "pass"
                elif variant == "unknown_check":
                    rows[0]["check"] = "not_a_check"
                else:
                    rows[0]["status"] = "unknown"
                with self.assertRaises(ValueError):
                    summarize(rows, RELEASE, CONDITIONS)

    def test_invalid_matrix_definition(self):
        for conditions in ([], [" "], ["same", "same"]):
            with self.assertRaises(ValueError):
                template(RELEASE, conditions)
        with self.assertRaises(ValueError):
            template("short", CONDITIONS)

    def test_cli_does_not_overwrite_and_pending_is_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "matrix.csv")
            args = [path, "--release", RELEASE, "--condition", CONDITIONS[0]]
            self.assertEqual(main(["init", *args]), 0)
            before = Path(path).read_bytes()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["check", *args]), 1)
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    main(["init", *args])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(Path(path).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
