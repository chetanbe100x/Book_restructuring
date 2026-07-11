# Compiled-content manifest

Create `work/compiled_content.json` after source review. The manifest is deterministic and keeps source provenance alongside editable content.

```json
{
  "book_name": "Class 10 Science 2026",
  "title_text": "CLASS 10 SCIENCE: PRACTICE BOOKLET",
  "sections": [
    {
      "kind": "heading",
      "level": 1,
      "text": "Chapter 3: Heat and Temperature",
      "source_ids": ["notes.pdf:p001"]
    },
    {
      "kind": "paragraph",
      "style": "Normal",
      "text": "1. Which scientist is known as the father of modern physics?",
      "source_ids": ["notes.pdf:p001"],
      "confidence": "high"
    },
    {
      "kind": "figure",
      "path": "work/figures/heating_curve.png",
      "caption": "Heating curve of a substance.",
      "source_ids": ["notes.pdf:p004"]
    },
    {
      "kind": "table",
      "rows": [["Item", "â†’", "Value"]],
      "source_ids": ["notes.pdf:p005"]
    },
    {
      "kind": "page_break",
      "source_ids": ["notes.pdf:p004"]
    }
  ]
}
```

Allowed `kind` values are `heading`, `paragraph`, `bilingual`, `equation`, `diagram_placeholder`, `figure`, `table`, and `page_break`.

- Use `heading.level` values 1â€“3.
- Use `style` for paragraph styles when needed; it defaults to `Normal`.
- Use `source_ids` for every section; source IDs come from `work/source_manifest.json`.
- Use `confidence` as `high`, `medium`, or `low`. Do not place `low` content in the final manifest without user confirmation.
- For figures, paths are relative to the book directory.
- For tables, provide a rectangular `rows` list. Cell text may contain newline characters.
- If the original manifest is unavailable, `scripts/extract_compiled_manifest.py` can recover a deterministic manifest and embedded figures from a verified DOCX. Recovered manifests are marked with a `provenance` field.
## Chemistry formula formatting

Keep the chemistry text chemically exact: element symbols retain their capitalization, atom counts are subscripted, ionic charges are superscripted, coefficients stay on the baseline, and physical states stay on the baseline in parentheses.

For editable Word output, use `runs` when a formula or equation needs formatting:

```json
{
  "kind": "paragraph",
  "runs": [
    {"text": "2H"},
    {"text": "2", "subscript": true},
    {"text": " + O"},
    {"text": "2", "subscript": true},
    {"text": " â†’ 2H"},
    {"text": "2", "subscript": true},
    {"text": "O"}
  ],
  "source_ids": ["chemistry.pdf:p012"]
}
```

Use the same pattern for common formulas: `Hâ‚‚O`, `COâ‚‚`, `Naâ‚‚SOâ‚„`, `NHâ‚„Cl`, `Alâ‚‚Oâ‚ƒÂ·xHâ‚‚O`, and `Ca(OH)â‚‚`. Write charges as superscript runs, for example `SOâ‚„Â²â»` or `CaÂ²âº`. Do not subscript a reaction coefficient such as the `2` in `2Hâ‚‚O`, and do not subscript state labels such as `(s)`, `(l)`, `(g)`, or `(aq)`. Preserve reaction arrows (`â†’`, `â‡Œ`) and the source equation order.
## Book-type profile

The assembler reads `compiled_content.json` as UTF-8 and emits editable Unicode DOCX text. It assigns all Word font slots and uses `Nirmala UI` for Devanagari runs by default. Each job should contain `book_type` and `language_mode` in `work/job.json`. Use `scripts/profile_book.py <book-dir>` to detect them, or pass explicit values when the source is known:

```powershell
python scripts/profile_book.py books/<book-slug> --book-type math-science --language-mode mixed-language
```

The supported book types are `hindi-workbook`, `english-textbook`, `math-science`, and `mixed-language`. The profile controls typography and extraction emphasis. A science book written in Hindi and English should normally use `book_type: math-science` with `language_mode: mixed-language`.

For paired bilingual content, use a borderless two-column section:

```json
{
  "kind": "bilingual",
  "pairs": [
    {"lang": "hi-IN", "text": "à¤ªà¥à¤°à¤¶à¥à¤¨ 1..."},
    {"lang": "en-US", "text": "Question 1..."}
  ],
  "source_ids": ["workbook.pdf:p003"]
}
```

For mathematics or science, keep LaTeX in an `equation` section and provide a readable `fallback` for DOCX output. Use `diagram_placeholder` when a source diagram must be redrawn or reviewed:

```json
{
  "kind": "equation",
  "latex": "E = mc^2",
  "fallback": "E = mcÂ²",
  "source_ids": ["textbook.pdf:p014"]
}
```
