#!/usr/bin/env python3
"""Assemble a DOCX with the selected subject-rule modules enabled."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm

from assemble_docx_legacy import add_bilingual_block, add_diagram_placeholder, add_equation, add_rich_runs, add_run_formatting, add_table, inferred_language, setup_styles
from content_normalization import normalize_manifest, write_normalization_reports


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    job_path = args.book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else {}
    manifest_path = args.manifest or args.book_dir / "work" / "compiled_content.json"
    content = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    subjects = job.get("subject_rules", content.get("subject_rules", []))
    content, changes = normalize_manifest(content, subjects=subjects)
    write_normalization_reports(args.book_dir, str(content["book_name"]), changes)

    profile = job.get("profile", {})
    default_font = profile.get("body_font", "Arial")
    language_mode = job.get("language_mode", profile.get("language_mode", "english-primary"))
    template = Path(__file__).resolve().parents[1] / "assets" / "raw_book_template.docx"
    document = Document(template)
    setup_styles(document, default_font)

    title = document.paragraphs[0] if document.paragraphs else document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.text = content.get("title_text", f"{content['book_name']}\nRaw Material")
    for run in title.runs:
        add_run_formatting(run, {"text": run.text, "bold": True, "font_size": 20}, default_font, inferred_language(run.text, language_mode))

    available_styles = {style.name for style in document.styles}
    for section in content["sections"]:
        kind = section["kind"]
        if kind == "heading":
            paragraph = document.add_paragraph(style=f"Heading {int(section.get('level', 1))}")
            add_rich_runs(paragraph, section.get("runs", section.get("text", "")), default_size=11, default_font=default_font, language_mode=language_mode)
        elif kind == "paragraph":
            style = section.get("style", "Normal")
            paragraph = document.add_paragraph(style=style if style in available_styles else "Normal")
            add_rich_runs(paragraph, section.get("runs", section.get("text", "")), default_font=default_font, language_mode=language_mode)
        elif kind == "bilingual":
            add_bilingual_block(document, section.get("pairs", []), default_font, language_mode)
        elif kind == "equation":
            add_equation(document, section, default_font, language_mode)
        elif kind == "diagram_placeholder":
            add_diagram_placeholder(document, section, default_font, language_mode)
        elif kind == "figure":
            path = args.book_dir / section["path"]
            if not path.exists():
                raise FileNotFoundError(path)
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.add_run().add_picture(str(path), width=Cm(15.5))
            caption = section.get("caption", "")
            if caption:
                caption_paragraph = document.add_paragraph()
                caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_rich_runs(caption_paragraph, caption, default_size=9, default_font=default_font, language_mode=language_mode)
                for run in caption_paragraph.runs:
                    run.italic = True
        elif kind == "table":
            add_table(document, section.get("rows", []), default_font, language_mode)
        elif kind == "page_break":
            document.add_page_break()
        else:
            raise ValueError(f"Unsupported section kind: {kind}")

    output = args.output or args.book_dir / "output" / f"{content['book_name']} - Raw Material.docx"
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    print(json.dumps({"output": str(output), "subjects": subjects, "normalization_changes": len(changes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
