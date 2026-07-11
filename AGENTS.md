# Repository Guidelines

## Project Structure

`framework_stage/` is the project root. Framework scripts live in `framework_stage/scripts/`; shared references and profiles are in `references/`, the DOCX template is in `assets/`, and regression tests are in `tests/`. Each book is isolated under `books/<book-slug>/`:

- `input/`: immutable source PDFs/DOCX files; do not edit them.
- `work/`: manifests, job configuration, validation reports, and intermediate assets.
- `review/`: unresolved-content and correction reports.
- `output/`: one canonical final DOCX.

Subject-specific behavior belongs in `scripts/subject_rules/<subject>.py` and must be registered in `subject_rules/registry.py`. Keep common Unicode, DOCX, reporting, and validation logic subject-neutral.

## Build, Test, and Development Commands

Run commands from `framework_stage/`:

```powershell
python -m pip install -r requirements.txt
python scripts/inventory_sources.py books/<book-slug>
python scripts/profile_book.py books/<book-slug> --subject-rule chemistry
python scripts/assemble_docx.py books/<book-slug>
python scripts/validate_book.py books/<book-slug>
python -m unittest discover -s tests -v
```

Use `restore_formula_runs.py` when normalizing an existing manifest explicitly. Do not run the Class 10 legacy formatter on a finished output without its confirmation flag.

## Coding Style and Naming

Use Python 3, four-space indentation, type hints for public functions, and small composable helpers. Use `snake_case` for functions/files, `PascalCase` for classes, and descriptive subject-rule names such as `chemistry.py`. Write UTF-8 files with `ensure_ascii=False` where user-facing Unicode is required.

## Testing Guidelines

Tests use the standard-library `unittest` runner. Name files `test_*.py` and cover both positive and fail-closed cases. Subject rules must test opt-in behavior, split formula runs, coefficients, charges, source-ID reporting, and unknown-subject rejection.

## Commits and Pull Requests

No Git history is available in this workspace, so no existing commit convention could be inferred. Use concise imperative subjects, for example `Add chemistry subject rules`. Pull requests should describe affected pipeline stages, include test results, identify generated artifacts, and confirm that source inputs remain unchanged.

## Safety

Never overwrite input files. Avoid committing generated DOCX files, reports, `__pycache__/`, or temporary render output unless explicitly required. Route uncertain content to `review/` rather than guessing.
