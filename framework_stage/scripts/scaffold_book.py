#!/usr/bin/env python3
"""Create the immutable-input book job structure."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError("Book name must contain letters or numbers.")
    return slug


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_name")
    parser.add_argument("--books-root", default="books")
    parser.add_argument("--book-type", choices=("auto", "hindi-workbook", "english-textbook", "math-science", "mixed-language"), default="auto")
    parser.add_argument("--language-mode", choices=("auto", "hindi-primary", "english-primary", "mixed-language"), default="auto")
    args = parser.parse_args()
    book_dir = Path(args.books_root) / slugify(args.book_name)
    for name in ("input", "output", "work", "review"):
        (book_dir / name).mkdir(parents=True, exist_ok=True)
    config = book_dir / "work" / "job.json"
    if not config.exists():
        config.write_text(json.dumps({"book_name": args.book_name, "slug": book_dir.name, "book_type": args.book_type, "language_mode": args.language_mode}, indent=2), encoding="utf-8")
    print(book_dir.resolve())


if __name__ == "__main__":
    main()
