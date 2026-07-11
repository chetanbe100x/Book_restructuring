# Subject rules

Subject rules are opt-in modules under `scripts/subject_rules/`.

## Enable rules for a job

```powershell
python scripts/profile_book.py books/<book-slug> --subject-rule chemistry
```

The selected names are stored in `work/job.json` as `subject_rules`. The assembler, manifest normalizer, DOCX normalizer, and content audit read that list.

## Add a future subject

1. Add `scripts/subject_rules/<subject>.py` with `normalize_text`, formula/content formatting, and `audit` functions matching the chemistry module interface.
2. Register it in `scripts/subject_rules/registry.py`.
3. Add fixtures under `tests/` proving opt-in behavior, high-confidence corrections, and review routing.
4. Run the standard assembly and validation commands.

Common Unicode/Hindi/font/report logic stays outside subject modules. A subject rule is never applied unless it is explicitly selected in `work/job.json` or passed with `--subject`.
