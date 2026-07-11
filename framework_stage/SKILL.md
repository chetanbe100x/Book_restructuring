---
name: compile-book-raw-material
description: Convert PDF and DOCX source material into a clean, editable raw-material book DOCX with typed text, editable formulas, redrawn figures, and a review queue for uncertain content.
---

# Compile Raw Book Material

Use this workflow for repeatable book-compilation jobs. Keep source files immutable and keep the complete job inside `framework_stage`.

## Operating principle

Let the framework perform most of the work. Use deterministic scripts for scaffolding, source inventory, hashing, profiling, normalization, DOCX assembly, validation, and reporting. Use AI only for judgment-heavy work that cannot be safely automated: handwriting transcription, ambiguous content, figure interpretation, source numbering review, and unresolved-content decisions.

Do not ask the user to manually create generated JSON files. The skill and framework create or maintain `work/job.json`, `work/source_manifest.json`, `work/numbering_review.json`, `work/compiled_content.json`, and `work/ai_handoff.json` during the job. Ask the user only for source files or clarification when the AI handoff contains genuinely unresolved content.

## Start and resume a job

From `framework_stage`, place immutable source PDFs/DOCX files locally in `books/<book-slug>/input/`, then run:

```powershell
python scripts/run_book_job.py "<book-name>" --subject-rule <subject>
```

The orchestrator scaffolds the four book folders, inventories and profiles the sources, and pauses with `work/ai_handoff.json` when AI artifacts are required. Complete the listed AI tasks, then run the same command again. It assembles and validates the final DOCX when the required artifacts are ready.

Use the lower-level scripts only for targeted reruns or debugging:

```powershell
python scripts/scaffold_book.py "<book-name>"
python scripts/inventory_sources.py books/<book-slug>
python scripts/profile_book.py books/<book-slug> --subject-rule <subject>
```

Read `references/content_manifest.md` before creating or editing `work/compiled_content.json`. Preserve source order, record `source_ids`, and include confidence for every manifest section.

## AI extraction and review

- Use text-native PDF/DOCX content directly; inspect only necessary pages from scans.
- Transcribe handwriting into editable manifest text and preserve source order.
- Redraw simple technical figures deterministically; use placeholders for unresolved figures.
- For handwritten or mixed pages, record source question numbers and option labels in `work/numbering_review.json`; preserve source gaps instead of inventing labels.
- Route low-confidence language, numbering, formulas, or figures to `review/` and ask for clarification rather than guessing.

## Subject rules and normalization

Common Unicode, Hindi, font, reporting, and DOCX behavior is subject-neutral. Subject-specific rules are opt-in modules under `scripts/subject_rules/`, registered in `subject_rules/registry.py`. Chemistry is currently supported. A new subject module must provide normalization/formatting and audit behavior, plus regression fixtures. Unknown subject names fail closed.

Chemistry remains separate because formulas require semantic formatting: coefficients and physical states stay baseline, atom counts become subscripts, ionic charges become superscripts, and formulas split across runs must be reconstructed. Keep these semantics in `scripts/subject_rules/chemistry.py`; do not apply chemistry behavior to unrelated subjects. `UNICODE_CHEMISTRY_HARDENING.md` is a reference checklist for this behavior, not a separate pipeline or a requirement for every book.

## Assembly and validation

The orchestrator runs assembly and validation after AI artifacts are complete. For a targeted manual run:

```powershell
python scripts/assemble_docx.py books/<book-slug>
python scripts/validate_book.py books/<book-slug>
```

Assembly normalizes Unicode/Hindi text, applies selected subject rules, writes editable Unicode DOCX runs, and generates normalization reports. Validation checks input hashes, numbering, layout, Unicode/font quality, selected subject rules, DOCX integrity, and render status. Render status is `passed` when conversion succeeds or `unavailable` when LibreOffice/`soffice` is not installed.

## Output discipline

Deliver only the canonical `output/<Book Name> - Raw Material.docx` unless internal files are requested. Keep machine reports in `work/` and user-facing correction reports in `review/`. Never overwrite input files. The Class 10 legacy formatter requires `--confirm-legacy-layout` and must not be run on a finished output.