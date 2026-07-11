#!/usr/bin/env python3
"""Inventory immutable source files and render scanned PDFs for visual triage."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from docx import Document
from pypdf import PdfReader


SUPPORTED = {".pdf", ".docx"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ordered_sources(input_dir: Path) -> list[Path]:
    order_file = input_dir / "source_order.txt"
    files = [p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED]
    if not order_file.exists():
        return sorted(files, key=lambda p: p.name.lower())
    requested = [line.strip() for line in order_file.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    lookup = {p.name: p for p in files}
    missing = [name for name in requested if name not in lookup]
    if missing:
        raise ValueError(f"source_order.txt references missing files: {missing}")
    remainder = sorted((p for p in files if p.name not in requested), key=lambda p: p.name.lower())
    return [lookup[name] for name in requested] + remainder


def pdf_record(path: Path, work_dir: Path) -> dict:
    reader = PdfReader(path)
    pages = []
    text_total = 0
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        text_total += len(text)
        pages.append({"source_id": f"{path.name}:p{index:03}", "page": index, "text_chars": len(text), "mode": "text" if text else "scan"})
    record = {"name": path.name, "type": "pdf", "sha256": sha256(path), "pages": pages, "text_native": bool(text_total)}
    if not text_total:
        render_pdf(path, work_dir / "renders" / path.stem)
    return record


def render_pdf(path: Path, destination: Path) -> None:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run([pdftoppm, "-png", "-r", "120", str(path), str(destination / "page")], check=True)


def docx_record(path: Path) -> dict:
    document = Document(path)
    nonempty = [p.text for p in document.paragraphs if p.text.strip()]
    return {
        "name": path.name,
        "type": "docx",
        "sha256": sha256(path),
        "sections": [{"source_id": f"{path.name}:document", "paragraphs": len(document.paragraphs), "nonempty_paragraphs": len(nonempty), "inline_shapes": len(document.inline_shapes)}],
        "text_native": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    args = parser.parse_args()
    input_dir, work_dir = args.book_dir / "input", args.book_dir / "work"
    if not input_dir.is_dir():
        raise ValueError(f"Missing input folder: {input_dir}")
    work_dir.mkdir(parents=True, exist_ok=True)
    sources = ordered_sources(input_dir)
    if not sources:
        raise ValueError("No PDF or DOCX sources found in input/.")
    records = [pdf_record(path, work_dir) if path.suffix.lower() == ".pdf" else docx_record(path) for path in sources]
    job = json.loads((work_dir / "job.json").read_text(encoding="utf-8"))
    manifest = {"book_name": job["book_name"], "sources": records}
    (work_dir / "source_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(work_dir / "source_manifest.json")


if __name__ == "__main__":
    main()

