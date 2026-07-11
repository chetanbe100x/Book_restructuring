#!/usr/bin/env python3
"""Fail-closed compatibility entry point for the Class 10 layout pass."""
from __future__ import annotations

import argparse
from pathlib import Path

from docx import Document

from docx_normalization import normalize_document
from reformat_booklet_legacy import OUTPUT, main as legacy_main


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the legacy Class 10 layout pass plus shared content normalization.")
    parser.add_argument("--confirm-legacy-layout", action="store_true", help="Required because this book-specific pass changes layout and writes the canonical output.")
    args = parser.parse_args()
    if not args.confirm_legacy_layout:
        raise SystemExit("Refusing to run the legacy index-based layout pass. Use --confirm-legacy-layout after reviewing the intermediate DOCX.")

    legacy_main()
    document = Document(OUTPUT)
    book_dir = Path(OUTPUT).parent.parent
    book_name = Path(OUTPUT).stem.removesuffix(" - Raw Material")
    changes = normalize_document(document, book_dir=book_dir, book_name=book_name)
    document.save(OUTPUT)
    print(f"Applied shared content normalization after legacy layout pass: {len(changes)} changes")


if __name__ == "__main__":
    main()
