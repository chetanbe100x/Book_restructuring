#!/usr/bin/env python3
"""Audit common document quality plus explicitly selected subject rules."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import zipfile

from docx import Document
from docx.oxml.ns import qn

from content_normalization import MOJIBAKE_MARKERS, has_devanagari
from subject_rules.registry import get_subject_rules, normalize_subject_names


def iter_paragraphs(document):
    for index, paragraph in enumerate(document.paragraphs, start=1):
        yield paragraph, f"body paragraph {index}"
    for table_index, table in enumerate(document.tables, start=1):
        for row_index, row in enumerate(table.rows, start=1):
            for cell_index, cell in enumerate(row.cells, start=1):
                for paragraph_index, paragraph in enumerate(cell.paragraphs, start=1):
                    yield paragraph, f"table {table_index}, row {row_index}, cell {cell_index}, paragraph {paragraph_index}"
    for section_index, section in enumerate(document.sections, start=1):
        for label, container in (("header", section.header), ("footer", section.footer)):
            for paragraph_index, paragraph in enumerate(container.paragraphs, start=1):
                yield paragraph, f"section {section_index} {label} paragraph {paragraph_index}"


def run_slots(run):
    rpr = run._r.rPr
    fonts = rpr.rFonts if rpr is not None else None
    slots = {}
    if fonts is not None:
        for name in ("ascii", "hAnsi", "eastAsia", "cs"):
            value = fonts.get(qn(f"w:{name}"))
            if value:
                slots[name] = value
    lang = rpr.find(qn("w:lang")) if rpr is not None else None
    return slots, lang.get(qn("w:val")) if lang is not None else None


def audit_paragraph(paragraph, location: str, subjects=None, errors=None, warnings=None) -> None:
    subjects = normalize_subject_names(subjects)
    errors = errors if errors is not None else []
    warnings = warnings if warnings is not None else []
    text = paragraph.text
    if "�" in text:
        errors.append({"location": location, "category": "replacement-character", "message": "U+FFFD found"})
    if any(0xE000 <= ord(char) <= 0xF8FF for char in text):
        errors.append({"location": location, "category": "private-use-character", "message": "Private-use character found"})
    for marker in MOJIBAKE_MARKERS:
        if marker in text:
            errors.append({"location": location, "category": "mojibake", "message": f"Marker {marker!r} found"})
    if any(token in text for token in ("vk;ju", "gsesVkbV", "ckDlkbV", "MksyksekbV", "ykbeLVksu")):
        errors.append({"location": location, "category": "legacy-hindi", "message": "Known legacy Hindi token found"})

    char_flags = []
    for run in paragraph.runs:
        slots, language = run_slots(run)
        if has_devanagari(run.text or ""):
            if language != "hi-IN":
                errors.append({"location": location, "category": "hindi-language", "message": f"Expected hi-IN, found {language!r}"})
            if not slots.get("cs") or not slots.get("eastAsia"):
                errors.append({"location": location, "category": "hindi-font", "message": "Devanagari run lacks cs/eastAsia font slots"})
        for _ in run.text or "":
            char_flags.append((bool(run.font.subscript), bool(run.font.superscript)))

    if "chemistry" in subjects:
        chemistry_errors, chemistry_warnings = get_subject_rules(subjects)["chemistry"].audit(text, char_flags)
        for item in chemistry_errors:
            errors.append({"location": location, **item})
        for item in chemistry_warnings:
            warnings.append({"location": location, **item})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--subject", dest="subjects", action="append", default=None)
    args = parser.parse_args()
    job_path = args.book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else {}
    subjects = args.subjects if args.subjects is not None else job.get("subject_rules", [])
    get_subject_rules(subjects)
    document = Document(args.output)
    errors, warnings = [], []
    for paragraph, location in iter_paragraphs(document):
        audit_paragraph(paragraph, location, subjects, errors, warnings)
    with zipfile.ZipFile(args.output) as archive:
        if archive.testzip() is not None:
            errors.append({"category": "docx-integrity", "message": "DOCX archive failed testzip()"})
    report = {"output": str(args.output), "subjects": normalize_subject_names(subjects), "errors": errors, "warnings": warnings, "status": "passed" if not errors else "failed"}
    report_path = args.report or args.book_dir / "work" / "content_audit_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "subjects": report["subjects"], "errors": len(errors), "warnings": len(warnings), "report": str(report_path)}, ensure_ascii=False))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
