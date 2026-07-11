#!/usr/bin/env python3
"""Profile a book and explicitly select subject-rule modules."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from subject_rules.registry import get_subject_rules, normalize_subject_names


PROFILE_PATH = Path(__file__).resolve().parents[1] / "references" / "book_type_profiles.json"
BOOK_TYPES = ("auto", "hindi-workbook", "english-textbook", "math-science", "mixed-language")
LANGUAGE_MODES = ("auto", "hindi-primary", "english-primary", "mixed-language")
HINDI_RE = re.compile(r"[\u0900-\u097f]")
ENGLISH_RE = re.compile(r"[A-Za-z]")
FORMULA_RE = re.compile(r"\b(?:[A-Z][a-z]?\d*){2,}\b")
SUBJECT_TERMS = ("math", "mathematics", "algebra", "geometry", "equation", "science", "physics", "chemistry", "biology", "chemical", "formula", "reaction", "force", "energy")
WORKBOOK_TERMS = ("workbook", "worksheet", "practice", "exercise", "प्रश्न", "अभ्यास")


def source_text(book_dir: Path) -> str:
    chunks = []
    for path in sorted((book_dir / "input").iterdir(), key=lambda item: item.name.lower()):
        if path.suffix.lower() == ".pdf":
            reader = PdfReader(path)
            chunks.extend((page.extract_text() or "") for page in reader.pages)
        elif path.suffix.lower() == ".docx":
            chunks.extend(paragraph.text for paragraph in Document(path).paragraphs)
    return "\n".join(chunks)


def detect(text: str, book_name: str) -> tuple[str, str, dict]:
    lowered = f"{book_name}\n{text}".lower()
    hindi = len(HINDI_RE.findall(text))
    english = len(ENGLISH_RE.findall(text))
    subject_hits = sum(lowered.count(term) for term in SUBJECT_TERMS)
    workbook_hits = sum(lowered.count(term) for term in WORKBOOK_TERMS)
    formulas = len(FORMULA_RE.findall(text))
    language_mode = "mixed-language" if hindi >= 20 and english >= 20 else "hindi-primary" if hindi > english else "english-primary"
    if subject_hits >= 2 or formulas >= 3:
        book_type = "math-science"
    elif language_mode == "hindi-primary" and workbook_hits:
        book_type = "hindi-workbook"
    elif language_mode == "mixed-language":
        book_type = "mixed-language"
    else:
        book_type = "english-textbook"
    return book_type, language_mode, {"hindi_characters": hindi, "english_letters": english, "subject_keyword_hits": subject_hits, "workbook_keyword_hits": workbook_hits, "formula_like_tokens": formulas}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--book-type", choices=BOOK_TYPES, default="auto")
    parser.add_argument("--language-mode", choices=LANGUAGE_MODES, default="auto")
    parser.add_argument("--subject-rule", dest="subjects", action="append", default=None, help="Enable a subject rule; repeat for multiple subjects.")
    args = parser.parse_args()

    job_path = args.book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    profiles = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    text = source_text(args.book_dir)
    detected_type, detected_language, evidence = detect(text, job["book_name"])
    book_type = detected_type if args.book_type == "auto" else args.book_type
    language_mode = detected_language if args.language_mode == "auto" else args.language_mode
    subjects = normalize_subject_names(args.subjects if args.subjects is not None else job.get("subject_rules", []))
    get_subject_rules(subjects)
    profile = dict(profiles[book_type])
    profile["language_mode"] = language_mode
    job.update({"book_type": book_type, "language_mode": language_mode, "subject_rules": subjects, "profile": profile, "profile_source": "auto" if args.book_type == "auto" and args.language_mode == "auto" else "manual", "profile_detection": evidence})
    job_path.write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"book_type": book_type, "language_mode": language_mode, "subject_rules": subjects, "profile_source": job["profile_source"], "evidence": evidence}, ensure_ascii=False))


if __name__ == "__main__":
    main()
