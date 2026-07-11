#!/usr/bin/env python3
"""Normalize a manifest using only the subject rules selected for the job."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from content_normalization import normalize_manifest, write_normalization_reports
from subject_rules.registry import normalize_subject_names


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--book-dir", type=Path)
    parser.add_argument("--subject", dest="subjects", action="append", default=None, help="Subject rule to enable; repeat for multiple subjects.")
    args = parser.parse_args()

    book_dir = args.book_dir or args.manifest.parent.parent
    job_path = book_dir / "work" / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else {}
    subjects = args.subjects if args.subjects is not None else job.get("subject_rules", [])
    data = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    normalized, changes = normalize_manifest(data, subjects=normalize_subject_names(subjects))
    output = args.output or args.manifest
    output.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    book_name = str(normalized.get("book_name", book_dir.name))
    work_report, review_report = write_normalization_reports(book_dir, book_name, changes)
    print(json.dumps({"output": str(output), "subjects": normalize_subject_names(subjects), "changes": len(changes), "work_report": str(work_report), "review_report": str(review_report)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
