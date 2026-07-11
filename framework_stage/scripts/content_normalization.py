"""Subject-aware normalization facade over the common framework layer."""
from __future__ import annotations

from copy import deepcopy
import re
import unicodedata

import content_normalization_legacy as _legacy
from content_normalization_legacy import MOJIBAKE_MARKERS, has_devanagari  # noqa: F401
from subject_rules.registry import get_subject_rules, normalize_subject_names


LEGACY_HINDI_MAP = _legacy.LEGACY_HINDI_MAP
HINDI_REPLACEMENTS = _legacy.HINDI_REPLACEMENTS


def normalize_text(text: str, *, subjects=None, source_ids=None, location="", changes=None) -> str:
    names = normalize_subject_names(subjects)
    original = text
    result = unicodedata.normalize("NFC", text)
    categories = set()
    for raw, new in LEGACY_HINDI_MAP.items():
        result = result.replace(raw, new)
    for raw, new in HINDI_REPLACEMENTS.items():
        result = result.replace(raw, new)
    if result != text:
        categories.add("unicode/hindi")

    for name, rule in get_subject_rules(names).items():
        updated, rule_changes = rule.normalize_text(result)
        if rule_changes:
            categories.add(f"subject:{name}")
            result = updated

    if has_devanagari(result):
        updated = re.sub(r" +([।,;:?!])", r"\1", result)
        updated = re.sub(r"([।?!])(?=\S)", r"\1 ", updated)
        updated = updated.replace(":.", ":").replace("|", "।")
        if updated != result:
            categories.add("hindi punctuation/spacing")
            result = updated

    if changes is not None and result != original:
        changes.append({
            "location": location,
            "source_ids": list(source_ids or []),
            "category": ", ".join(sorted(categories)) or "unicode normalization",
            "before": original,
            "after": result,
            "confidence": "high",
        })
    return result


def _rich_runs(value: list[dict], *, subjects, source_ids, location, changes) -> list[dict]:
    names = normalize_subject_names(subjects)
    runs = [deepcopy(run) for run in value if isinstance(run, dict)]
    for index, run in enumerate(runs):
        run["text"] = normalize_text(str(run.get("text", "")), subjects=names, source_ids=source_ids, location=f"{location}/run {index + 1}", changes=changes)
    if "chemistry" not in names:
        return runs
    chemistry = get_subject_rules(names)["chemistry"]
    joined = "".join(str(run.get("text", "")) for run in runs)
    if not chemistry.contains_formula_candidate(joined):
        return runs
    offsets = []
    cursor = 0
    for run in runs:
        text = str(run.get("text", ""))
        offsets.append((cursor, cursor + len(text), run))
        cursor += len(text)
    output = []
    for spec, start, _ in chemistry.formula_specs(joined):
        template = {}
        for left, right, run in offsets:
            if left <= start < max(right, left + 1):
                template = {key: deepcopy(val) for key, val in run.items() if key not in {"text", "subscript", "superscript"}}
                break
        template.update(spec)
        output.append(template)
    if output != runs and changes is not None:
        changes.append({
            "location": location,
            "source_ids": list(source_ids or []),
            "category": "subject:chemistry rich-run formatting",
            "before": joined,
            "after": "".join(item.get("text", "") for item in output),
            "confidence": "high",
        })
    return output


def normalize_value(value, *, subjects=None, source_ids=None, location="", changes=None):
    names = normalize_subject_names(subjects)
    if isinstance(value, str):
        result = normalize_text(value, subjects=names, source_ids=source_ids, location=location, changes=changes)
        if "chemistry" in names:
            chemistry = get_subject_rules(names)["chemistry"]
            if chemistry.contains_formula_candidate(result):
                runs = chemistry.formula_specs(result)
                if any(spec.get("subscript") or spec.get("superscript") for spec, _, _ in runs):
                    output = [spec for spec, _, _ in runs]
                    if changes is not None:
                        changes.append({"location": location, "source_ids": list(source_ids or []), "category": "subject:chemistry rich-run formatting", "before": value, "after": "".join(item.get("text", "") for item in output), "confidence": "high"})
                    return output
        return result
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return _rich_runs(value, subjects=names, source_ids=source_ids, location=location, changes=changes)
    return value


def normalize_manifest(manifest: dict, *, subjects=None) -> tuple[dict, list[dict]]:
    normalized = deepcopy(manifest)
    names = normalize_subject_names(subjects if subjects is not None else normalized.get("subject_rules", []))
    if names:
        normalized["subject_rules"] = names
    changes = []
    for section_index, section in enumerate(normalized.get("sections", []), start=1):
        source_ids = section.get("source_ids", [])
        base = f"section {section_index}"
        for key in ("text", "caption", "fallback"):
            if key in section:
                section[key] = normalize_value(section[key], subjects=names, source_ids=source_ids, location=f"{base}/{key}", changes=changes)
        if "runs" in section:
            section["runs"] = normalize_value(section["runs"], subjects=names, source_ids=source_ids, location=f"{base}/runs", changes=changes)
        for pair_index, pair in enumerate(section.get("pairs", []), start=1):
            location = f"{base}/pair {pair_index}"
            if "text" in pair:
                pair["text"] = normalize_value(pair["text"], subjects=names, source_ids=source_ids, location=location, changes=changes)
            if "runs" in pair:
                pair["runs"] = normalize_value(pair["runs"], subjects=names, source_ids=source_ids, location=location, changes=changes)
        for row_index, row in enumerate(section.get("rows", []), start=1):
            for cell_index, cell in enumerate(row, start=1):
                row[cell_index - 1] = normalize_value(cell, subjects=names, source_ids=source_ids, location=f"{base}/row {row_index}/cell {cell_index}", changes=changes)
    return normalized, changes


normalize_rich_runs = _rich_runs
write_normalization_reports = _legacy.write_normalization_reports
