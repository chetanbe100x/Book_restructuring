#!/usr/bin/env python3
"""Apply common and selected subject rules to an existing editable DOCX."""
from __future__ import annotations

import json
from pathlib import Path

from assemble_docx_legacy import set_font_slots, set_run_language
from content_normalization import has_devanagari, normalize_rich_runs, write_normalization_reports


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


def _run_style(run) -> dict:
    return {"bold": run.bold, "italic": run.italic, "underline": run.underline, "font_name": run.font.name}


def normalize_document(document, *, book_dir: Path, book_name: str):
    job_path = book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else {}
    subjects = job.get("subject_rules", [])
    changes = []
    for paragraph, location in iter_paragraphs(document):
        original_runs = list(paragraph.runs)
        if not original_runs:
            continue
        specs = [{"text": run.text or "", **_run_style(run)} for run in original_runs]
        normalized = normalize_rich_runs(specs, subjects=subjects, source_ids=[], location=location, changes=changes)
        if normalized == specs:
            continue
        for run in list(paragraph.runs):
            paragraph._p.remove(run._r)
        for spec in normalized:
            run = paragraph.add_run(str(spec.get("text", "")))
            for key in ("bold", "italic", "underline"):
                if spec.get(key) is not None:
                    setattr(run, key, spec[key])
            font = "Mangal" if has_devanagari(run.text or "") else (spec.get("font_name") or "Times New Roman")
            set_font_slots(run, font)
            set_run_language(run, "hi-IN" if has_devanagari(run.text or "") else "en-US")
            if spec.get("subscript"):
                run.font.subscript = True
            if spec.get("superscript"):
                run.font.superscript = True
    write_normalization_reports(book_dir, book_name, changes)
    return changes
