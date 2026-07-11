#!/usr/bin/env python3
"""Fail a book job when source-verified labels are absent from the final DOCX."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from docx import Document


def question_pattern(label: str) -> re.Pattern[str]:
    return re.compile(rf"^\s*{re.escape(label)}[.)]\s*", re.IGNORECASE)


def option_present(text: str, label: str) -> bool:
    escaped = re.escape(label)
    return bool(re.search(rf"\({escaped}\)|(?<![A-Za-z0-9]){escaped}[.)](?![A-Za-z0-9])", text, re.IGNORECASE))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-file", type=Path)
    args = parser.parse_args()
    review_file = args.review_file or args.book_dir / "work" / "numbering_review.json"
    if not review_file.exists():
        raise RuntimeError(f"Missing mandatory numbering review file: {review_file}")
    review = json.loads(review_file.read_text(encoding="utf-8-sig"))
    output = args.output
    if output is None:
        candidates = sorted((args.book_dir / "output").glob("*.docx"))
        if len(candidates) != 1:
            raise RuntimeError("Expected exactly one final DOCX in output/ or pass --output.")
        output = candidates[0]
    paragraphs = [paragraph.text.strip() for paragraph in Document(output).paragraphs if paragraph.text.strip()]
    failures: list[dict] = []
    for check in review.get("checks", []):
        anchor = check["anchor"]
        matches = [index for index, paragraph in enumerate(paragraphs) if anchor.lower() in paragraph.lower()]
        if len(matches) != 1:
            failures.append({"anchor": anchor, "reason": "anchor missing or ambiguous", "matches": len(matches)})
            continue
        index = matches[0]
        label = str(check["expected_question_label"])
        if not question_pattern(label).search(paragraphs[index]):
            failures.append({"anchor": anchor, "reason": f"missing question label {label}", "actual": paragraphs[index]})
            continue
        next_question = next((offset for offset in range(index + 1, len(paragraphs)) if re.match(r"^\s*(?:H)?\d+[.)]\s*", paragraphs[offset])), min(len(paragraphs), index + 8))
        option_text = "\n".join(paragraphs[index:next_question])
        missing_options = [label for label in check.get("expected_option_labels", []) if not option_present(option_text, label)]
        if missing_options:
            failures.append({"anchor": anchor, "reason": "missing option labels", "missing": missing_options})
    report = {"output": str(output), "checks": len(review.get("checks", [])), "failures": failures, "status": "passed" if not failures else "failed"}
    report_path = args.book_dir / "work" / "numbering_review_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(report_path)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
