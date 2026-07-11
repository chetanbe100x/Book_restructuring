# Book restructuring framework

`framework_stage` is the complete project root. Keep source files in `books/<book-slug>/input/` and generated artifacts in that book's `output/`, `work/`, and `review/` folders. Input files are immutable.

## Install dependencies

From `framework_stage/`:

```powershell
python -m pip install -r requirements.txt
```

## Skill-driven orchestration

Run the complete workflow with one command:

```powershell
python scripts/run_book_job.py "Class 10 Science Practice Booklet" --subject-rule chemistry
```

The orchestrator scaffolds the job, inventories and profiles local sources, then pauses with `work/ai_handoff.json` when AI must create the compiled-content or numbering-review artifacts. Run the same command again after the skill completes those artifacts; it then assembles and validates the final DOCX.
## Standard build and validation

```powershell
python scripts/inventory_sources.py books/<book-slug>
python scripts/profile_book.py books/<book-slug> --subject-rule chemistry
python scripts/assemble_docx.py books/<book-slug>
python scripts/audit_numbering.py books/<book-slug>
python scripts/validate_book.py books/<book-slug>
python -m unittest discover -s tests -v
```

Create `books/<book-slug>/work/compiled_content.json` after source review. See `references/content_manifest.md`.

The book skill creates or maintains work/job.json, work/source_manifest.json, and work/numbering_review.json during scaffolding, source inventory, profiling, and review. These files are job-local and ignored by Git; do not create them manually in a clone.

## Profiles and subject rules

`profile_book.py` records the book type, language mode, typography, and selected `subject_rules` in `work/job.json`. Subject rules are opt-in; repeat `--subject-rule` for multiple subjects. Add future rules under `scripts/subject_rules/<subject>.py` and register them in `scripts/subject_rules/registry.py`.

## Unicode, formulas, and reports

`assemble_docx.py` performs common Unicode/Hindi normalization and selected subject normalization before assembly. Chemistry rules reconstruct formulas across split runs, keep coefficients and physical states on the baseline, and apply editable subscript/superscript runs. `validate_book.py` checks source immutability, numbering, layout, content quality, DOCX integrity, and render status.

Reports are written to `work/normalization_report.json`, `work/content_audit_report.json`, and `review/<Book Name> - Correction Report.md`. Keep exactly one canonical final DOCX in `output/`.

## Existing Class 10 job

The Class 10 formatter is a legacy, book-specific pass for an unformatted intermediate DOCX. It fails closed unless run with `--confirm-legacy-layout`; do not run it on a finished output. The recovered manifest and embedded figures are already stored under that job's `work/` directory.

If a manifest is missing but a verified DOCX remains, use `scripts/extract_compiled_manifest.py`. The recovered manifest preserves paragraphs, page breaks, tables, figures, and provenance.
