"""Run from weekly-follow-up with python3 -B -m unittest discover -s tests."""

from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

CASE = Path(__file__).resolve().parents[1]
SCRIPT = CASE / "classify.py"


def classify(path):
    return subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True)


class FollowUpTest(unittest.TestCase):
    def test_sample_accounts_for_all_ids_but_leaves_the_decision_open(self):
        result = classify(CASE / "requests.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Include (8): R01 R02 R03 R04 R05 R06 R07 R08\n", result.stdout)
        self.assertIn("Exclude (3): R09 R10 R11\n", result.stdout)
        self.assertIn("Review (1): R12=pending_customer\n", result.stdout)
        self.assertIn("VERIFIED:", result.stdout)
        self.assertTrue(result.stdout.splitlines()[-1].startswith("HOLD:"), result.stdout)

    def test_swapped_statuses_change_membership_even_when_totals_match(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "swapped.csv"
            for rows, included, excluded in (
                ("A,open\nB,closed\n", "A", "B"),
                ("A,closed\nB,open\n", "B", "A"),
            ):
                with self.subTest(open_id=included):
                    source.write_text("id,status\n" + rows, encoding="utf-8")
                    result = classify(source)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"Include (1): {included}\n", result.stdout)
                    self.assertIn(f"Exclude (1): {excluded}\n", result.stdout)
                    self.assertNotIn("HOLD:", result.stdout)

    def test_equal_totals_can_hide_a_missing_and_duplicated_id(self):
        verify_ids = runpy.run_path(str(SCRIPT))["verify_ids"]
        with self.assertRaisesRegex(ValueError, "missing.*B.*extra.*A"):
            verify_ids(["A", "B", "C"], ["A", "A", "C"])

    def test_invalid_input_stops_before_printing_a_partial_list(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "weekly sample.csv"
            for bad_row in ("A,closed", ",open", "B,", "B,open,closed"):
                with self.subTest(row=bad_row):
                    data = f"id,status\nA,open\n{bad_row}\n"
                    source.write_text(data, encoding="utf-8")
                    result = classify(source)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("STOP:", result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(source.read_text(encoding="utf-8"), data)
