#!/usr/bin/env python3
"""Recover a deterministic compiled-content manifest from an existing DOCX."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


PROVENANCE = "recovered-existing-docx:document"


def image_paths(document: Document, book_dir: Path) -> dict[str, str]:
    figures_dir = book_dir / "work" / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}
    for rel_id, rel in document.part.rels.items():
        if "image" not in rel.reltype:
            continue
        filename = Path(rel.target_ref).name
        destination = figures_dir / filename
        destination.write_bytes(rel.target_part.blob)
        paths[rel_id] = (Path("work") / "figures" / filename).as_posix()
    return paths


def section_source() -> list[str]:
    return [PROVENANCE]


def rich_value(container):
    """Return plain text unless Word run formatting needs to be preserved."""
    runs = []
    has_formatting = False
    for run in container.runs:
        spec = {"text": run.text or ""}
        if run.bold:
            spec["bold"] = True
            has_formatting = True
        if run.italic:
            spec["italic"] = True
            has_formatting = True
        if run.underline:
            spec["underline"] = True
            has_formatting = True
        if run.font.subscript:
            spec["subscript"] = True
            has_formatting = True
        if run.font.superscript:
            spec["superscript"] = True
            has_formatting = True
        runs.append(spec)
    if has_formatting:
        return runs
    return container.text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_docx", type=Path)
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    document = Document(args.source_docx)
    image_map = image_paths(document, args.book_dir)
    paragraphs = list(document.paragraphs)
    paragraph_index = 0
    title_text = ""
    sections: list[dict] = []

    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = paragraphs[paragraph_index]
            paragraph_index += 1
            if paragraph_index == 1 and paragraph.style.name == "Title":
                title_text = paragraph.text
                continue

            drawings = paragraph._p.xpath(".//a:blip")
            if drawings:
                for drawing in drawings:
                    rel_id = drawing.get(qn("r:embed"))
                    if rel_id not in image_map:
                        raise RuntimeError(f"Missing extracted image relationship: {rel_id}")
                    sections.append({"kind": "figure", "path": image_map[rel_id], "source_ids": section_source()})
                if paragraph.text:
                    paragraph_value = rich_value(paragraph)
                    sections.append({"kind": "paragraph", "style": paragraph.style.name, "source_ids": section_source(), **({"runs": paragraph_value} if isinstance(paragraph_value, list) else {"text": paragraph_value})})
                continue

            if paragraph._p.xpath('.//w:br[@w:type="page"]'):
                sections.append({"kind": "page_break", "source_ids": section_source()})
                continue

            paragraph_value = rich_value(paragraph)
            sections.append({
                "kind": "paragraph",
                "style": paragraph.style.name,
                "source_ids": section_source(),
                **({"runs": paragraph_value} if isinstance(paragraph_value, list) else {"text": paragraph_value}),
            })
        elif tag == "tbl":
            table_index = len([section for section in sections if section["kind"] == "table"])
            table = document.tables[table_index]
            sections.append({
                "kind": "table",
                "rows": [[rich_value(cell) for cell in row.cells] for row in table.rows],
                "source_ids": section_source(),
            })

    job = json.loads((args.book_dir / "work" / "job.json").read_text(encoding="utf-8"))
    manifest = {
        "book_name": job["book_name"],
        "book_type": job.get("book_type"),
        "language_mode": job.get("language_mode"),
        "title_text": title_text or f"{job['book_name']}\nRaw Material",
        "provenance": "Recovered from the verified existing DOCX because the original compiled_content.json was absent.",
        "sections": sections,
    }
    output = args.output or args.book_dir / "work" / "compiled_content.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()