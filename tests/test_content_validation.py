"""Batch 8 tests: content schema + static validator."""
from __future__ import annotations
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase
from DasSpiel.data.content_validator import validate_all_content, ValidationReport


class TestContentValidation(_TempSavesDirTestCase):

    def test_validate_all_content_returns_zero_errors(self):
        report = validate_all_content()
        if report.errors:
            msg = "\n".join(f"  ERROR  {e}" for e in report.errors)
            self.fail(f"Content validation found {len(report.errors)} error(s):\n{msg}")

    def test_validate_all_content_returns_report(self):
        report = validate_all_content()
        self.assertIsInstance(report, ValidationReport)
        self.assertIsInstance(report.errors, list)
        self.assertIsInstance(report.warnings, list)

    def test_content_validator_no_side_effects(self):
        """Validator must be idempotent and not modify registries."""
        report1 = validate_all_content()
        report2 = validate_all_content()
        self.assertEqual(len(report1.errors), len(report2.errors))


if __name__ == "__main__":
    unittest.main()
