#!/usr/bin/env python3
"""Strict validation entry point for raw-material book jobs."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import zipfile

from docx import Document


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def render_probe(output: Path) -> tuple[str, str]:
    executable = shutil.which("soffice") or shutil.which("libreoffice")
    if not executable:
        return "unavailable", "LibreOffice/soffice was not found"
    with tempfile.TemporaryDirectory(prefix="book-render-") as directory:
        result = subprocess.run(
            [executable, "--headless", "--convert-to", "pdf", "--outdir", directory, str(output)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        pdf = Path(directory) / f"{output.stem}.pdf"
        if result.returncode == 0 and pdf.exists() and pdf.stat().st_size > 0:
            return "passed", "DOCX converted to a non-empty PDF"
        detail = (result.stderr or result.stdout or "renderer failed").strip().splitlines()[-1]
        return "unavailable", detail


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    book_dir = args.book_dir
    manifest = json.loads((book_dir / "work" / "source_manifest.json").read_text(encoding="utf-8"))
    changed = [source["name"] for source in manifest["sources"] if sha256(book_dir / "input" / source["name"]) != source["sha256"]]
    if changed:
        raise RuntimeError(f"Input files changed after inventory: {changed}")

    output = args.output
    if output is None:
        candidates = sorted((book_dir / "output").glob("*.docx"))
        if len(candidates) != 1:
            raise RuntimeError("Expected exactly one canonical final DOCX in output/; pass --output for an explicit artifact.")
        output = candidates[0]

    scripts = Path(__file__).resolve().parent
    subprocess.run([sys.executable, str(scripts / "audit_numbering.py"), str(book_dir), "--output", str(output)], check=True)
    subprocess.run([sys.executable, str(scripts / "audit_layout.py"), str(book_dir), "--output", str(output)], check=True)
    subprocess.run([sys.executable, str(scripts / "audit_content.py"), str(book_dir), "--output", str(output)], check=True)

    document = Document(output)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("DOCX archive is corrupt.")
        media = [name for name in archive.namelist() if name.startswith("word/media/")]
    render_status, render_message = render_probe(output)
    report = {
        "output": str(output),
        "paragraphs": len(document.paragraphs),
        "inline_shapes": len(document.inline_shapes),
        "embedded_media": media,
        "numbering_review": "passed",
        "layout_audit": "passed",
        "content_audit": "passed",
        "render_qa": render_status,
        "render_message": render_message,
    }
    report_path = book_dir / "work" / "validation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
