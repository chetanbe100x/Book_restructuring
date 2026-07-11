---
name: compile-book-raw-material
description: Convert PDF and DOCX source material into a clean, editable raw-material book DOCX with typed text, editable formulas, redrawn figures, and a review queue for uncertain content.
---

# Compile Raw Book Material

Use this workflow for repeatable book-compilation jobs. Keep source files immutable and keep the complete job inside `framework_stage`.

## Start a job

From `framework_stage`, scaffold a book:

```powershell
python scripts/scaffold_book.py books/<book-slug>
python scripts/inventory_sources.py books/<book-slug>
python scripts/profile_book.py books/<book-slug> --subject-rule chemistry
```

The scaffold creates `input/`, `output/`, `work/`, and `review/`.
For the full framework-led flow, run `python scripts/run_book_job.py "<book-name>" --subject-rule <subject>`. It runs deterministic stages and writes `work/ai_handoff.json` when AI must contribute. Repeat the command after the skill creates the requested artifacts.

Read `references/content_manifest.md` before creating `work/compiled_content.json`. Record `source_ids` and confidence for every manifest section.

The workflow creates or maintains work/job.json, work/source_manifest.json, and work/numbering_review.json; these are local job artifacts and should not be manually added to a cloned skeleton.

## Extraction and review

- Use text-native PDF/DOCX content directly; inspect only necessary pages from scans.
- Transcribe handwriting into editable manifest text and preserve source order.
- Redraw simple technical figures deterministically; use placeholders for unresolved figures.
- Preserve source question and option labels. Do not invent gaps.
- Route low-confidence language, numbering, formulas, or figures to `review/`.

## Subject rules

Common Unicode, Hindi, font, reporting, and DOCX behavior is subject-neutral. Subject-specific rules are opt-in modules under `scripts/subject_rules/`, registered in `subject_rules/registry.py`. Chemistry is currently supported. A new subject module must provide normalization/formatting and audit behavior, plus regression fixtures. Unknown subject names fail closed.

## Assembly and validation

Run:

```powershell
python scripts/restore_formula_runs.py books/<book-slug>/work/compiled_content.json --book-dir books/<book-slug>
python scripts/assemble_docx.py books/<book-slug>
python scripts/validate_book.py books/<book-slug>
```

Assembly normalizes Unicode/Hindi text, applies selected subject rules, writes editable Unicode DOCX runs, and generates normalization reports. Chemistry keeps coefficients and physical states baseline, atom counts subscripted, and charges superscripted—even when a formula was split across runs.

Validation checks input hashes, numbering, layout, Unicode/font quality, selected subject rules, DOCX integrity, and render status. Render status is `passed` when conversion succeeds or `unavailable` when LibreOffice/`soffice` is not installed.

## Output discipline

Deliver only the canonical `output/<Book Name> - Raw Material.docx` unless internal reports are requested. Keep machine reports in `work/` and user-facing correction reports in `review/`. The Class 10 legacy formatter requires `--confirm-legacy-layout` and must not be run on a finished output.
