# Numbering and option review

For every handwritten or mixed source page, create `work/numbering_review.json` before final validation. Record each question that carries a visible number or MCQ option labels in the source. Do not invent missing numbers: source gaps are valid when the review file omits that expected label.

```json
{
  "checks": [
    {
      "source_ids": ["notes.pdf:p001"],
      "anchor": "Which scientist is known as the father of modern physics?",
      "expected_question_label": "1",
      "expected_option_labels": ["a", "b", "c", "d"]
    },
    {
      "source_ids": ["notes.pdf:p029"],
      "anchor": "How is an ammeter connected in an electric circuit?",
      "expected_question_label": "1",
      "expected_option_labels": []
    }
  ]
}
```

- `anchor` is a distinctive phrase from the final typed question.
- `expected_question_label` is the exact label seen in the source, without punctuation. Use `H1` only when the source itself uses `H1`.
- `expected_option_labels` must follow the source convention, such as `a,b,c,d`, `i,ii,iii,iv`, or `1,2,3,4`.
- Each check must be visually verified against the source page, not OCR alone.
