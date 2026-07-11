#!/usr/bin/env python3
"""Assemble an editable DOCX from a normalized content manifest."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

LANGUAGE_CHUNK_RE = re.compile(r"[\u0900-\u097f]+|[A-Za-z]+|[^\u0900-\u097fA-Za-z]+")
DEVANAGARI_FONT = "Nirmala UI"


def set_font_slots(target, font_name: str) -> None:
    """Set every Word font slot so Unicode scripts do not depend on fallback."""
    target.font.name = font_name
    r_pr = target._element.get_or_add_rPr() if hasattr(target, "_element") else target._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for slot in ("ascii", "hAnsi", "eastAsia", "cs"):
        r_fonts.set(qn(f"w:{slot}"), font_name)


def font_for_text(text: str, requested_font: str | None, default_font: str) -> str:
    """Use a Devanagari-capable font for Hindi unless the manifest overrides it."""
    if requested_font:
        return requested_font
    if re.search(r"[\u0900-\u097f]", text):
        return DEVANAGARI_FONT
    return default_font


def setup_styles(document: Document, body_font: str = "Arial") -> None:
    section = document.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    normal = document.styles["Normal"]
    set_font_slots(normal, body_font)
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11)):
        style = document.styles[name]
        set_font_slots(style, body_font)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(31, 78, 121)


def clear_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = OxmlElement(f"w:{edge}")
        tag.set(qn("w:val"), "nil")
        borders.append(tag)
    tbl_pr.append(borders)


def set_cell_width(cell, width: Cm) -> None:
    cell.width = width
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width.cm / 2.54 * 1440)))
    tc_w.set(qn("w:type"), "dxa")


def set_run_language(run, language: str | None) -> None:
    if not language:
        return
    r_pr = run._r.get_or_add_rPr()
    lang = r_pr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        r_pr.append(lang)
    lang.set(qn("w:val"), language)


def add_run_formatting(run, spec: dict, default_font: str = "Arial", default_language: str | None = None) -> None:
    text = str(spec.get("text", ""))
    set_font_slots(run, font_for_text(text, spec.get("font_name"), default_font))
    if "font_size" in spec:
        run.font.size = Pt(float(spec["font_size"]))
    if spec.get("bold") is not None:
        run.bold = bool(spec["bold"])
    if spec.get("italic") is not None:
        run.italic = bool(spec["italic"])
    if spec.get("underline") is not None:
        run.underline = bool(spec["underline"])
    if spec.get("subscript"):
        run.font.subscript = True
    if spec.get("superscript"):
        run.font.superscript = True
    set_run_language(run, spec.get("lang", default_language))


def inferred_language(text: str, language_mode: str) -> str | None:
    if language_mode == "mixed-language":
        if re.search(r"[\u0900-\u097f]", text):
            return "hi-IN"
        if re.search(r"[A-Za-z]", text):
            return "en-US"
    if language_mode == "hindi-primary":
        return "hi-IN"
    if language_mode == "english-primary":
        return "en-US"
    return None


def add_text_value(paragraph, text: str, default_size: float, default_font: str, language_mode: str) -> None:
    if language_mode != "mixed-language":
        run = paragraph.add_run(text)
        add_run_formatting(run, {"text": text}, default_font, inferred_language(text, language_mode))
        run.font.size = Pt(default_size)
        return
    for chunk in LANGUAGE_CHUNK_RE.findall(text):
        run = paragraph.add_run(chunk)
        add_run_formatting(run, {"text": chunk}, default_font, inferred_language(chunk, language_mode))
        run.font.size = Pt(default_size)


def add_rich_runs(paragraph, value, default_size: float = 10.5, default_font: str = "Arial", language_mode: str = "english-primary") -> None:
    """Add plain text or manifest run objects with language and formula formatting."""
    if isinstance(value, str):
        add_text_value(paragraph, value, default_size, default_font, language_mode)
        return
    for spec in value or []:
        if not isinstance(spec, dict):
            raise TypeError("Rich text runs must be objects with a text field")
        run = paragraph.add_run(str(spec.get("text", "")))
        add_run_formatting(run, spec, default_font, inferred_language(str(spec.get("text", "")), language_mode))
        if "font_size" not in spec:
            run.font.size = Pt(default_size)


def add_table(document: Document, rows: list[list[str | list[dict]]], default_font: str, language_mode: str) -> None:
    if not rows:
        return
    columns = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=columns)
    table.autofit = False
    table.alignment = 0
    clear_table_borders(table)
    default_width = Cm(15.5 / columns)
    for row, values in zip(table.rows, rows):
        for index, cell in enumerate(row.cells):
            set_cell_width(cell, default_width)
            value = values[index] if index < len(values) else ""
            cell.text = ""
            for paragraph in cell.paragraphs:
                add_rich_runs(paragraph, value, default_size=11, default_font=default_font, language_mode=language_mode)
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
    return table


def add_bilingual_block(document: Document, pairs, default_font: str, language_mode: str) -> None:
    """Render paired Hindi-English content as a borderless two-column block."""
    if isinstance(pairs, dict):
        pairs = [pairs]
    pairs = list(pairs or [])
    if not pairs:
        return
    table = document.add_table(rows=1, cols=len(pairs))
    table.autofit = False
    table.alignment = 0
    clear_table_borders(table)
    width = Cm(15.5 / len(pairs))
    for cell, pair in zip(table.rows[0].cells, pairs):
        set_cell_width(cell, width)
        cell.text = ""
        paragraph = cell.paragraphs[0]
        add_rich_runs(paragraph, pair.get("runs", pair.get("text", "")), default_font=default_font, language_mode=language_mode)
        for run in paragraph.runs:
            set_run_language(run, pair.get("lang"))


def add_equation(document: Document, section: dict, default_font: str, language_mode: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fallback = section.get("fallback", section.get("text", section.get("latex", "")))
    add_rich_runs(paragraph, section.get("runs", fallback), default_font=default_font, language_mode=language_mode)
    for run in paragraph.runs:
        run.italic = True


def add_diagram_placeholder(document: Document, section: dict, default_font: str, language_mode: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    label = section.get("label", section.get("text", "Diagram"))
    add_rich_runs(paragraph, f"[Diagram placeholder: {label}]", default_font=default_font, language_mode=language_mode)
    for run in paragraph.runs:
        run.italic = True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    manifest_path = args.manifest or args.book_dir / "work" / "compiled_content.json"
    content = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    job_path = args.book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else {}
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
            level = int(section.get("level", 1))
            paragraph = document.add_paragraph(style=f"Heading {level}")
            add_rich_runs(paragraph, section.get("runs", section.get("text", "")), default_size=11, default_font=default_font, language_mode=language_mode)
        elif kind == "paragraph":
            style = section.get("style", "Normal")
            if style not in available_styles:
                style = "Normal"
            paragraph = document.add_paragraph(style=style)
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
    print(output)


if __name__ == "__main__":
    main()
