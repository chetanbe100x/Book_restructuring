#!/usr/bin/env python3
"""Audit final DOCX for layout structure, spacing, character corrections, and cleanups."""
import argparse
import re
import sys
from pathlib import Path
from docx import Document

HYPHEN_OR_DOT_LINE = re.compile(r"^[-\.]+$")

def main() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    parser = argparse.ArgumentParser()
    parser.add_argument("book_dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if not args.output.exists():
        print(f"Error: Output file {args.output} does not exist.")
        sys.exit(1)

    doc = Document(args.output)
    paragraphs = list(doc.paragraphs)

    errors = []

    # Check 1: No digit-only paragraphs (residual page numbers)
    for idx, p in enumerate(paragraphs):
        txt = p.text.strip()
        if txt.isdigit():
            errors.append(f"Paragraph {idx} is just a number '{txt}' (possible page number residue).")

    # Check 2: English character 'F' inside Devanagari word runs (mixed chars)
    devanagari_f_pattern = re.compile(r"[\u0900-\u097f]F|F[\u0900-\u097f]")
    for idx, p in enumerate(paragraphs):
        if devanagari_f_pattern.search(p.text):
            errors.append(f"Paragraph {idx} contains mixed 'F' inside Hindi text: '{p.text[:60]}...'")

    # Check 3: Dotted lines immediately following Unit or Chapter headings
    for idx, p in enumerate(paragraphs):
        text_lower = p.text.strip().lower()
        if text_lower.startswith(("unit", "chapter", "अध्याय", "इकाई")):
            check_idx = idx + 1
            while check_idx < len(paragraphs):
                check_p = paragraphs[check_idx]
                check_text = check_p.text.strip()
                if not check_text:
                    check_idx += 1
                    continue
                if HYPHEN_OR_DOT_LINE.match(check_text):
                    errors.append(f"Heading in Paragraph {idx} '{p.text[:40]}' is followed by unwanted divider/dotted line in Paragraph {check_idx}.")
                    check_idx += 1
                else:
                    break

    # Check 4: Dotted line length
    for idx, p in enumerate(paragraphs):
        txt = p.text.strip()
        if re.match(r"^\.+$", txt):
            if len(txt) < 140:
                errors.append(f"Dotted line in Paragraph {idx} is too short ({len(txt)} characters). Should span full text width (>= 140 characters).")

    # Report results
    if errors:
        print("\n--- Layout Audit FAILED with the following issues: ---")
        for err in errors[:20]:
            print(f"- {err}")
        if len(errors) > 20:
            print(f"... and {len(errors) - 20} more errors.")
        sys.exit(1)
    else:
        print("PASS: Layout audit passed successfully (no page number residue, no mixed F characters, full-width dotted lines, and clean headings)!")
        sys.exit(0)

if __name__ == "__main__":
    main()
