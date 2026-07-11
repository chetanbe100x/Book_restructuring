import sys
import unittest
from pathlib import Path

from docx import Document

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from assemble_docx_legacy import set_font_slots, set_run_language  # noqa: E402
from audit_content import audit_paragraph  # noqa: E402
from content_normalization import normalize_manifest, normalize_rich_runs, normalize_text, normalize_value  # noqa: E402
from subject_rules.registry import get_subject_rules  # noqa: E402


class SubjectRuleTests(unittest.TestCase):
    def test_registry_loads_chemistry(self):
        self.assertIn("chemistry", get_subject_rules(["chemistry"]))

    def test_unknown_subject_fails_closed(self):
        with self.assertRaises(ValueError):
            get_subject_rules(["astronomy"])

    def test_legacy_hindi_is_common_normalization(self):
        self.assertEqual(normalize_text("1- gsesVkbV"), "1- बॉक्साइट")

    def test_chemistry_rule_is_opt_in(self):
        self.assertEqual(normalize_text("Al2O32H2O"), "Al2O32H2O")
        self.assertEqual(normalize_text("Al2O32H2O", subjects=["chemistry"]), "Al2O3·2H2O")

    def test_formula_split_across_runs_is_reassembled(self):
        runs = normalize_rich_runs([{"text": "Na"}, {"text": "2"}, {"text": "SO"}, {"text": "4"}], subjects=["chemistry"], source_ids=[], location="fixture", changes=[])
        self.assertEqual("".join(run["text"] for run in runs), "Na2SO4")
        self.assertTrue(runs[1].get("subscript"))
        self.assertTrue(runs[-1].get("subscript"))

    def test_coefficient_and_charge_layout(self):
        coefficient = normalize_value("2H2O", subjects=["chemistry"])
        self.assertFalse(coefficient[0].get("subscript"))
        self.assertTrue(any(run["text"] == "2" and run.get("subscript") for run in coefficient))
        charge = normalize_value("Mg2+", subjects=["chemistry"])
        self.assertTrue(charge[1].get("superscript"))
        self.assertTrue(charge[2].get("superscript"))

    def test_manifest_keeps_subject_and_source_ids(self):
        manifest = {"book_name": "Fixture", "sections": [{"kind": "paragraph", "text": "H2SO4", "source_ids": ["fixture:p001"]}]}
        normalized, changes = normalize_manifest(manifest, subjects=["chemistry"])
        self.assertEqual(normalized["subject_rules"], ["chemistry"])
        self.assertTrue(any("fixture:p001" in change["source_ids"] for change in changes))

    def test_audit_uses_only_selected_subjects(self):
        document = Document()
        paragraph = document.add_paragraph()
        hindi = paragraph.add_run("अम्ल")
        set_font_slots(hindi, "Nirmala UI")
        set_run_language(hindi, "hi-IN")
        formula = paragraph.add_run("H")
        set_font_slots(formula, "Arial")
        digit = paragraph.add_run("2")
        set_font_slots(digit, "Arial")
        digit.font.subscript = True
        errors, warnings = [], []
        audit_paragraph(paragraph, "fixture paragraph", [], errors, warnings)
        self.assertEqual(errors, [])
        audit_paragraph(paragraph, "fixture paragraph", ["chemistry"], errors, warnings)


if __name__ == "__main__":
    unittest.main()
