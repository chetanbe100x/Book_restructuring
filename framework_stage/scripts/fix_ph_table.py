from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


FRAMEWORK_ROOT = Path(__file__).resolve().parents[1]
BOOK = FRAMEWORK_ROOT / "books" / "class-10-science-practice-booklet"
OUTPUT = BOOK / "output" / "Class 10 Science Practice Booklet - Raw Material.docx"


def set_cell_width(cell, width: Cm) -> None:
    cell.width = width
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width.cm / 2.54 * 1440)))
    tc_w.set(qn("w:type"), "dxa")


def clear_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = OxmlElement(f"w:{edge}")
        tag.set(qn("w:val"), "nil")
        borders.append(tag)
    tbl_pr.append(borders)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def remove_paragraph(paragraph) -> None:
    paragraph._element.getparent().remove(paragraph._element)


def main() -> None:
    document = Document(OUTPUT)
    paragraphs = document.paragraphs
    question = next(p for p in paragraphs if p.text == "Q. 1. The pH values of some substances are as follows.")
    analysis = next(p for p in paragraphs if p.text.startswith("उपरोक् सारणी में दिए आंकड़ों"))
    start = paragraphs.index(question) + 1
    end = paragraphs.index(analysis)
    removed = paragraphs[start:end]
    expected = 24
    if len(removed) != expected:
        raise RuntimeError(f"Expected {expected} loose table paragraphs; found {len(removed)}.")

    values = [
        ("खाने का सोडा\nBaking soda", "→", "8.2"),
        ("नींबू का रस\nLemon juice", "→", "2.2"),
        ("सिरका\nVinegar", "→", "5.5"),
        ("सोडियम हाइड्रोकसाइड विलयन\nSodium hydroxide solution", "→", "13"),
    ]
    table = document.add_table(rows=len(values), cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    clear_table_borders(table)
    for row, value in zip(table.rows, values):
        prevent_row_split(row)
        for cell, width in zip(row.cells, (Cm(10.3), Cm(1.4), Cm(2.1))):
            set_cell_width(cell, width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for cell, text in zip(row.cells, value):
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if cell is row.cells[0] else WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(text)
            run.font.name = "Arial"
            run.font.size = Pt(11)

    question._p.addnext(table._tbl)
    for paragraph in removed:
        remove_paragraph(paragraph)
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
