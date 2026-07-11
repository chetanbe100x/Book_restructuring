# Unicode, Hindi, and Chemistry Hardening

The standard pipeline now normalizes content before DOCX assembly and audits the final artifact before delivery.

## Standard commands

```powershell
python scripts/restore_formula_runs.py books/<book-slug>/work/compiled_content.json --book-dir books/<book-slug>
python scripts/assemble_docx.py books/<book-slug>
python scripts/validate_book.py books/<book-slug>
```

`assemble_docx.py` also normalizes the manifest in memory, writes `work/normalization_report.json`, and writes a readable report under `review/`.

## Hardening behavior

- Hindi text is NFC-normalized, legacy tokens are converted only when the mapping is high-confidence, and Devanagari runs receive `hi-IN` plus `cs`/`eastAsia` font slots.
- Chemistry formulas are reconstructed across adjacent runs. Coefficients remain baseline; atom counts become subscript runs; ionic charges become superscript runs; states remain baseline.
- Ambiguous content is not guessed. Add it to the review queue and resolve it in the manifest.
- `validate_book.py` runs numbering, layout, content, DOCX-integrity, and render-probe checks. It rejects high-confidence Unicode, Hindi-font, and chemistry-format failures.
- A job should contain exactly one canonical final DOCX in `output/`; reports belong in `work/` and `review/`.

## Report artifacts

- `work/normalization_report.json`: machine-readable before/after changes with source IDs.
- `work/content_audit_report.json`: final-document quality gate.
- `review/<Book Name> - Correction Report.md`: user-readable correction summary and change log.
